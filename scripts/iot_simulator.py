"""
iot_simulator.py
================
Simula actualizaciones de ocupación (aforo) para TODOS los POIs
nacionales (Museum y Beach) publicando via MQTT al IoT Agent.

Ciclo: 5 minutos (300 segundos) — práctico para 540 dispositivos.
Algoritmo: random walk coherente por dispositivo.

Uso:
    python scripts/iot_simulator.py
"""

import paho.mqtt.client as mqtt
import time
import json
import random

MQTT_BROKER = "localhost"
MQTT_PORT = 1883
API_KEY = "touristkey"

UPDATE_INTERVAL_SECONDS = 300  # 5 minutos

# ---------------------------------------------------------------------------
# Tabla de dispositivos: device_id + rango de aforo realista por tipo
# Generada a partir de la misma lista de ciudades que generate_national_data.py
# ---------------------------------------------------------------------------

def _slugify(name: str) -> str:
    return (name.replace(" ", "")
                .replace("á", "a").replace("é", "e").replace("í", "i")
                .replace("ó", "o").replace("ú", "u").replace("ñ", "n")
                .replace("Á", "A").replace("É", "E").replace("Í", "I")
                .replace("Ó", "O").replace("Ú", "U").replace("Ñ", "N")
                .replace("ü", "u").replace("ö", "o")
                .replace("(", "").replace(")", "").replace(",", "")
                .replace("'", "").replace("-", ""))


CITIES = [
    {"name": "Madrid",                    "coastal": False},
    {"name": "Barcelona",                 "coastal": True},
    {"name": "Valencia",                  "coastal": True},
    {"name": "Bilbao",                    "coastal": True},
    {"name": "Salamanca",                 "coastal": False},
    {"name": "Sevilla",                   "coastal": False},
    {"name": "Pamplona",                  "coastal": False},
    {"name": "Zaragoza",                  "coastal": False},
    {"name": "Málaga",                    "coastal": True},
    {"name": "Oviedo",                    "coastal": False},
    {"name": "Valladolid",                "coastal": False},
    {"name": "Granada",                   "coastal": False},
    {"name": "Ciudad Real",               "coastal": False},
    {"name": "Alicante",                  "coastal": True},
    {"name": "Murcia",                    "coastal": True},
    {"name": "La Coruña",                "coastal": True},
    {"name": "Santiago de Compostela",    "coastal": False},
    {"name": "Cádiz",                     "coastal": True},
    {"name": "León",                      "coastal": False},
    {"name": "Las Palmas de Gran Canaria","coastal": True},
    {"name": "Santander",                 "coastal": True},
    {"name": "Burgos",                    "coastal": False},
    {"name": "Palma de Mallorca",         "coastal": True},
    {"name": "Jaén",                      "coastal": False},
    {"name": "Huelva",                    "coastal": True},
    {"name": "Segovia",                   "coastal": False},
]

# Eliminar duplicados
seen = set()
CITIES_UNIQUE = []
for c in CITIES:
    if c["name"] not in seen:
        seen.add(c["name"])
        CITIES_UNIQUE.append(c)
CITIES = CITIES_UNIQUE


def build_device_list() -> list:
    """
    Construye la lista de dispositivos MQTT alineada con los entity_ids
    generados por generate_national_data.py.
    """
    devices = []

    for city in CITIES:
        slug = _slugify(city["name"])
        coastal = city["coastal"]

        museum_count = 6
        beach_count = 6 if coastal else 0

        # Museums: entidades urn:ngsi-ld:Museum:{slug}{01..06}
        for i in range(1, museum_count + 1):
            entity_name = f"urn:ngsi-ld:Museum:{slug}{i:02d}"
            device_id = f"sensor_museum_{slug}_{i:02d}"
            devices.append({
                "id": device_id,
                "entity_name": entity_name,
                "type": "museum",
                "min_occ": 0,
                "max_occ": 100,
                "delta": 5,
            })

        # Beaches (solo ciudades costeras): urn:ngsi-ld:Beach:{slug}{01..06}
        for i in range(1, beach_count + 1):
            entity_name = f"urn:ngsi-ld:Beach:{slug}{i:02d}"
            device_id = f"sensor_beach_{slug}_{i:02d}"
            devices.append({
                "id": device_id,
                "entity_name": entity_name,
                "type": "beach",
                "min_occ": 50,
                "max_occ": 500,
                "delta": 20,
            })

    return devices


DEVICES = build_device_list()


def build_initial_state() -> dict:
    """Inicializa el aforo de cada dispositivo con un valor aleatorio."""
    state = {}
    for d in DEVICES:
        state[d["id"]] = random.randint(d["min_occ"], d["max_occ"])
    return state


# ---------------------------------------------------------------------------
# MQTT Setup
# ---------------------------------------------------------------------------

def on_connect(client, userdata, flags, rc, properties=None):
    status = "OK" if rc == 0 else f"Error (rc={rc})"
    print(f"[MQTT] Conexión al broker: {status}")


try:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
except AttributeError:
    client = mqtt.Client()

client.on_connect = on_connect
client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main():
    print("=" * 60)
    print(f"  SmartTourism IoT Simulator — Nacional")
    print(f"  Dispositivos: {len(DEVICES)} (Museums + Beaches)")
    print(f"  Ciclo de actualización: {UPDATE_INTERVAL_SECONDS}s ({UPDATE_INTERVAL_SECONDS//60} min)")
    print("=" * 60)

    state = build_initial_state()

    try:
        iteration = 0
        while True:
            iteration += 1
            print(f"\n[Ciclo {iteration}] Publicando {len(DEVICES)} lecturas...")
            published = 0

            for device in DEVICES:
                topic = f"/{API_KEY}/{device['id']}/attrs"

                # Random walk coherente
                current = state[device["id"]]
                delta = random.randint(-device["delta"], device["delta"])
                new_occ = max(device["min_occ"], min(device["max_occ"], current + delta))
                state[device["id"]] = new_occ

                payload = json.dumps({"o": new_occ})
                client.publish(topic, payload)
                published += 1

            print(f"  ✓ {published} publicaciones enviadas")
            print(f"  → Próxima actualización en {UPDATE_INTERVAL_SECONDS}s "
                  f"({UPDATE_INTERVAL_SECONDS // 60} min)...")
            time.sleep(UPDATE_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print("\n[MQTT] Deteniendo simulador...")
    finally:
        client.loop_stop()
        client.disconnect()
        print("[MQTT] Desconectado. Fin del simulador.")


if __name__ == "__main__":
    main()
