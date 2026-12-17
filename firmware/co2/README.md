# CO2 stanice – XIAO ESP32C3 + SCD41

Dvě stejné stanice (Roklinka, Rohan). Měří CO2, teplotu a vlhkost a každé
2 minuty posílají průměr na server. Která místnost je která, určuje jen klíč
v `config.py` – firmware je pro obě stejný.

## Zapojení

| LaskaKit SCD41 | XIAO ESP32C3 |
|---|---|
| VCC (3V3) | 3V3 |
| GND | GND |
| SDA | D4 (GPIO 6) |
| SCL | D5 (GPIO 7) |

- Přes konektor μŠup stačí kabel s rozpojeným koncem, nebo 4 vodiče na lištu 2,54 mm.
- Pull-up odpory má modul na sobě. Zkontroluj pájecí můstek pro napájení/pull-upy
  podle popisu na stránce LaskaKitu.
- Napájení XIAO z USB adaptéru 5 V.

**Umístění:** ve výšce hlavy vsedě, ne u okna, dveří, topení ani přímo u postele
(vydechovaný vzduch). Desku dej pod čidlo, ne nad něj – ESP32 hřeje.

**Kalibrace:** SCD41 se sám dolaďuje podle nejnižší hodnoty za týden – předpokládá,
že místnost aspoň jednou týdně pořádně vyvětráš (venku je ~420 ppm). První týden
může ukazovat o pár desítek ppm vedle.

## Instalace

1. Na Pi pro každou místnost:
   ```bash
   sudo -u meteo meteo-manage add-station co2_roklinka "Roklinka"
   sudo -u meteo meteo-manage add-station co2_rohan "Rohan"
   ```
2. Do XIAO nahraj MicroPython pro **ESP32-C3** (micropython.org/download/ESP32_GENERIC_C3)
   – v Thonny: Nástroje → Možnosti → Interpret → MicroPython (ESP32) → Instalovat.
3. `config.example.py` ulož jako `config.py`, doplň Wi-Fi a klíč dané místnosti.
4. Nahraj `main.py` a `config.py`, restart. V konzoli uvidíš každé měření a odeslání.

Teplotu doladíš v `TEMP_OFFSET` (o kolik čidlo ukazuje víc než teploměr, výchozí 4 °C).
