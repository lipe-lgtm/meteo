# CO2 stanice – Seeed XIAO ESP32C3 + LaskaKit SCD41 (MicroPython)
#
# Jeden firmware pro všechny místnosti; která to je, určuje klíč v config.py
# (server ho přiřadí stanici, např. co2_rohan). Měří CO2, teplotu a vlhkost,
# každé 2 minuty posílá průměr za ten interval a diagnostiku čidla.
#
# Zapojení a instalace: firmware/co2/README.md

import gc
import json
import time

import network
import urequests
from machine import I2C, Pin, reset, reset_cause

from config import API_KEY, PASSWORD, SERVER, SSID

try:
    from config import TEMP_OFFSET          # samoohřev čidla a desky, °C
except ImportError:
    TEMP_OFFSET = 4.0
try:
    from config import ALTITUDE             # nadmořská výška místa v metrech (Praha ~250)
except ImportError:
    ALTITUDE = 250

FW_VERSION = "co2-2026-12-17"
INGEST_URL = SERVER + "/api/v1/ingest"
SEND_EVERY = 120          # s
SAMPLE_EVERY = 5          # SCD41 dává novou hodnotu každých 5 s

# XIAO ESP32C3: D4 = GPIO6 (SDA), D5 = GPIO7 (SCL)
i2c = I2C(0, sda=Pin(6), scl=Pin(7), freq=100_000)
SCD41_ADDR = 0x62

DIAG = {"scd41": {"ok": None, "err": None}}
wifi = network.WLAN(network.STA_IF)
RESET_CAUSE = reset_cause()


# ------------------------------------------------------------------ SCD41

def _crc(data):
    """CRC-8 podle datasheetu Sensirion (polynom 0x31, začátek 0xFF)."""
    crc = 0xFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def _cmd(code, args=None, delay_ms=1):
    buf = bytearray([code >> 8, code & 0xFF])
    if args is not None:
        word = bytes([args >> 8, args & 0xFF])
        buf += word + bytes([_crc(word)])
    i2c.writeto(SCD41_ADDR, buf)
    time.sleep_ms(delay_ms)


def _read(code, words, delay_ms=1):
    _cmd(code, delay_ms=delay_ms)
    raw = i2c.readfrom(SCD41_ADDR, words * 3)
    out = []
    for i in range(words):
        chunk = raw[i * 3:i * 3 + 2]
        if _crc(chunk) != raw[i * 3 + 2]:
            raise ValueError("CRC chyba")
        out.append(chunk[0] << 8 | chunk[1])
    return out


def scd41_start():
    """Nastavení probíhá jen v klidovém stavu, proto nejdřív stop."""
    if SCD41_ADDR not in i2c.scan():
        raise OSError("nenalezen na I2C (SDA D4, SCL D5)")
    _cmd(0x3F86, delay_ms=500)                              # stop_periodic_measurement
    _cmd(0x241D, int(TEMP_OFFSET * 65536 / 175))            # set_temperature_offset (datasheet: × 2^16 / 175)
    _cmd(0x2427, int(ALTITUDE))                             # set_sensor_altitude
    _cmd(0x21B1)                                            # start_periodic_measurement
    print(f"SCD41 běží (offset {TEMP_OFFSET} °C, výška {ALTITUDE} m)")


def scd41_ready():
    return (_read(0xE4B8, 1)[0] & 0x07FF) != 0             # get_data_ready_status


def scd41_read():
    co2, t, rh = _read(0xEC05, 3)                           # read_measurement
    return co2, -45 + 175 * t / 65535, 100 * rh / 65535


# ------------------------------------------------------------------ síť

def connect_wifi():
    if wifi.isconnected():
        return True
    wifi.active(True)
    wifi.connect(SSID, PASSWORD)
    for _ in range(40):
        if wifi.isconnected():
            print("Wi-Fi:", wifi.ifconfig()[0])
            return True
        time.sleep(0.5)
    print("Wi-Fi se nepřipojila")
    return False


def send(co2, temp, hum):
    block = {}
    if co2 is not None:
        block = {"co2": round(co2), "temperature": round(temp, 1), "humidity": round(hum, 1)}
    payload = {
        "sensors": {"co2": block},
        "uptime": time.time(),
        "diag": {"fw": FW_VERSION, "rssi": wifi.status("rssi"), "mem": gc.mem_free(),
                 "reset": RESET_CAUSE, "sensors": DIAG},
    }
    # bajty, ne text: urequests počítá délku těla z len() – s diakritikou by nesedla
    body = json.dumps(payload).encode("utf-8")
    resp = urequests.post(INGEST_URL, data=body, timeout=10,
                          headers={"X-API-Key": API_KEY, "Content-Type": "application/json"})
    status = resp.status_code
    resp.close()
    print("Odesláno, HTTP", status)
    return status == 200


# ------------------------------------------------------------------ hlavní smyčka

def main():
    print(f"CO2 stanice {FW_VERSION}")
    started = False
    samples = []
    last_send = time.time()
    failures = 0

    while True:
        if not started:
            try:
                scd41_start()
                started = True
                DIAG["scd41"] = {"ok": None, "err": None}
            except Exception as e:  # noqa: BLE001
                DIAG["scd41"] = {"ok": False, "err": str(e) or type(e).__name__}
                print("SCD41:", DIAG["scd41"]["err"])

        if started:
            try:
                if scd41_ready():
                    co2, t, rh = scd41_read()
                    if 0 < co2 < 40000:
                        samples.append((co2, t, rh))
                        DIAG["scd41"] = {"ok": True, "err": None, "co2": co2}
            except Exception as e:  # noqa: BLE001
                DIAG["scd41"] = {"ok": False, "err": str(e) or type(e).__name__}
                print("SCD41 čtení:", e)
                started = False                     # příště znovu inicializovat

        if time.time() - last_send >= SEND_EVERY:
            last_send = time.time()
            if samples:
                n = len(samples)
                avg = [sum(s[i] for s in samples) / n for i in range(3)]
                print(f"CO2 {avg[0]:.0f} ppm, {avg[1]:.1f} °C, {avg[2]:.0f} % ({n} vzorků)")
            else:
                avg = [None, None, None]
            samples = []
            try:
                if connect_wifi() and send(*avg):
                    failures = 0
                else:
                    failures += 1
            except Exception as e:  # noqa: BLE001
                failures += 1
                print("Odeslání selhalo:", e)
            if failures >= 15:                      # ~půl hodiny bez spojení
                reset()
            gc.collect()

        time.sleep(SAMPLE_EVERY)


main()
