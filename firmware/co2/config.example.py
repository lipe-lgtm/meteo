# Zkopíruj jako config.py na XIAO (vedle main.py) a vyplň. Do gitu nepatří.

SSID = "nazev-wifi"
PASSWORD = "heslo-wifi"

# Pi v domácí síti, port 8088 = vstup jen pro stanice
SERVER = "http://192.168.1.109:8088"

# Klíč pro tuto místnost – na Pi:
#   sudo -u meteo meteo-manage add-station co2_roklinka "Roklinka"
#   sudo -u meteo meteo-manage add-station co2_rohan "Rohan"
API_KEY = "mk_..."

# Samoohřev čidla a desky (°C). Porovnej s teploměrem a dolaď.
TEMP_OFFSET = 4.0

# Nadmořská výška místa v metrech – zpřesní CO2 (tlak vzduchu)
ALTITUDE = 250
