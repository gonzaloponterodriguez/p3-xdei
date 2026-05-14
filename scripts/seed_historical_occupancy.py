"""
seed_historical_occupancy.py
Inyecta datos históricos de ocupación en QuantumLeap para evitar Cold Start.

Lógica:
1. Obtiene todos los POIs (PointOfInterest, Museum, Beach, etc.) desde Orion CB.
2. Genera una serie temporal de las últimas 24 horas para cada POI.
3. Genera curvas lógicas de ocupación usando funciones matemáticas (seno/coseno).
4. Envía cada punto de datos a QuantumLeap directamente via POST /v2/notify,
   imitando a Orion CB e incluyendo TimeInstant para indexación temporal en CrateDB.

Ejecutar: python scripts/seed_historical_occupancy.py
"""

import requests
import sys
import math
import time
from datetime import datetime, timedelta

# --- CONFIGURACIÓN ---
ORION_URL = "http://localhost:1026"
QL_NOTIFY_URL = "http://localhost:8668/v2/notify"

HEADERS_NO_CONTENT = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Accept": "application/json",
}

HEADERS_WITH_CONTENT = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

# Parámetros de configuración
HOURS_BACK = 24  # Número de horas de histórico a generar
HOURS_INTERVAL = 1  # Intervalo entre puntos de datos (1 hora)


def wait_for_service(url: str, name: str, timeout: int = 30) -> bool:
    """Espera a que un servicio esté listo."""
    print(f"  Checking {name} at {url}...")
    for attempt in range(timeout):
        try:
            headers = HEADERS_NO_CONTENT if "1026" in url else None
            r = requests.get(url, headers=headers, timeout=3)
            if r.status_code < 500:
                print(f"  ✓ {name} is ready (HTTP {r.status_code}).")
                return True
        except requests.RequestException:
            pass
        
        if attempt < timeout - 1:
            time.sleep(1)
    
    print(f"  ✗ {name} is not responding after {timeout}s.")
    return False


def get_all_pois() -> list:
    """
    Obtiene todos los POIs desde Orion CB.
    Busca entidades de tipo: PointOfInterest, Museum, Beach, Plaza, Stadium, etc.
    """
    print("  Fetching all POIs from Orion CB...")
    poi_types = ["PointOfInterest", "Museum", "Beach", "Plaza", "Stadium"]
    all_pois = []
    
    for poi_type in poi_types:
        try:
            # Query con idPattern para obtener todas las entidades de ese tipo
            r = requests.get(
                f"{ORION_URL}/v2/entities",
                params={"type": poi_type, "limit": 1000},
                headers=HEADERS_NO_CONTENT,
                timeout=10,
            )
            r.raise_for_status()
            pois = r.json()
            print(f"    Found {len(pois)} entities of type '{poi_type}'.")
            all_pois.extend(pois)
        except requests.RequestException as e:
            print(f"    Warning: Could not fetch {poi_type}: {e}")
    
    print(f"  Total POIs found: {len(all_pois)}")
    return all_pois


def generate_occupancy_curve(hour_of_day: int, base_value: float = 50) -> float:
    """
    Genera un valor de ocupación coherente basado en la hora del día.
    Usa una función de seno para simular patrones realistas:
    - Baja por la noche (0-6h)
    - Picos a mediodía (11-14h)
    - Repunte por la tarde (16-20h)
    - Baja de nuevo por la noche (21-23h)
    """
    # Normalizar hora a rango [0, 2π]
    phase = (hour_of_day / 24.0) * 2 * math.pi
    
    # Componentes de la curva
    # Componente principal: pico al mediodía
    main_wave = math.sin(phase - math.pi / 2) * 0.4 + 0.5  # Oscila entre 0.1 y 0.9
    
    # Componentes secundarias para mayor realismo
    # Baja por la mañana muy temprana
    night_dip = 0.2 if hour_of_day < 6 else 1.0
    
    # Pico de la tarde
    afternoon_boost = 1.1 if 16 <= hour_of_day <= 20 else 1.0
    
    # Combinar componentes
    occupancy = base_value * main_wave * night_dip * afternoon_boost
    
    # Agregar variabilidad aleatoria (±5%)
    import random
    occupancy += random.uniform(-5, 5)
    
    # Limitar a rango [0, 100]
    occupancy = max(0, min(100, occupancy))
    
    return round(occupancy, 2)


def send_historical_data_to_quantumleap(poi: dict, timestamp: datetime, occupancy: float):
    """
    Envía un punto de datos histórico a QuantumLeap imitando a Orion CB.
    
    Incluye:
    - Los datos del POI con el atributo 'occupancy' actualizado
    - TimeInstant (DateTime) con la fecha/hora histórica para indexación en CrateDB
    """
    
    # Preparar el payload que imita a Orion
    payload = {
        "subscriptionId": "seed-historical",
        "data": [
            {
                "id": poi["id"],
                "type": poi["type"],
                "occupancy": {
                    "type": "Number",
                    "value": occupancy,
                    "metadata": {
                        "TimeInstant": {
                            "type": "DateTime",
                            "value": timestamp.isoformat() + "Z"
                        }
                    }
                }
            }
        ]
    }
    
    try:
        r = requests.post(
            QL_NOTIFY_URL,
            json=payload,
            headers=HEADERS_WITH_CONTENT,
            timeout=5,
        )
        
        if r.status_code not in [200, 201, 204]:
            print(f"    ⚠️  HTTP {r.status_code} when sending data for {poi['id']}")
            if r.text:
                print(f"       Response: {r.text[:200]}")
        
        return r.status_code < 300
        
    except requests.RequestException as e:
        print(f"    ✗ Error sending data for {poi['id']}: {str(e)[:100]}")
        return False


def seed_historical_data(pois: list):
    """
    Inyecta datos históricos para cada POI.
    Para cada POI, genera 24 puntos de datos (uno por hora) desde hace 24 horas.
    """
    if not pois:
        print("  No POIs to seed.")
        return
    
    print(f"\n  Generating historical data for {len(pois)} POIs...")
    print(f"  Time range: last {HOURS_BACK} hours, interval: {HOURS_INTERVAL}h\n")
    
    now = datetime.utcnow()
    start_time = now - timedelta(hours=HOURS_BACK)
    
    total_data_points = 0
    successful_sends = 0
    
    for poi_idx, poi in enumerate(pois):
        print(f"  [{poi_idx + 1}/{len(pois)}] Seeding {poi['type']}:{poi['id']}...", end=" ")
        
        poi_data_points = 0
        poi_successful = 0
        
        # Generar serie temporal: un punto cada HOURS_INTERVAL horas
        current_time = start_time
        hour_of_day = current_time.hour
        
        while current_time <= now:
            # Generar valor de ocupación coherente
            occupancy = generate_occupancy_curve(hour_of_day)
            
            # Enviar a QuantumLeap
            if send_historical_data_to_quantumleap(poi, current_time, occupancy):
                poi_successful += 1
            
            poi_data_points += 1
            total_data_points += 1
            
            # Avanzar en el tiempo
            current_time += timedelta(hours=HOURS_INTERVAL)
            hour_of_day = current_time.hour
            
            # Pequeña pausa para evitar sobrecargar el servidor
            time.sleep(0.05)
        
        successful_sends += poi_successful
        print(f"✓ {poi_successful}/{poi_data_points} data points sent")
    
    print(f"\n  Seeding completed!")
    print(f"  Total data points: {total_data_points}")
    print(f"  Successfully sent: {successful_sends}/{total_data_points}")
    
    if successful_sends > 0:
        success_rate = (successful_sends / total_data_points) * 100
        print(f"  Success rate: {success_rate:.1f}%\n")
        return True
    else:
        print("  ✗ No data points were successfully sent!\n")
        return False


def main():
    print("=" * 70)
    print("  SmartTourism — Historical Occupancy Data Seeding for QuantumLeap")
    print("=" * 70)
    print()
    
    # Esperar a que Orion esté listo
    if not wait_for_service(f"{ORION_URL}/version", "Orion CB", timeout=30):
        print("  Aborting: Orion CB is not ready.")
        sys.exit(1)
    
    print()
    
    # Esperar a que QuantumLeap esté listo
    if not wait_for_service(QL_NOTIFY_URL, "QuantumLeap", timeout=30):
        print("  Warning: QuantumLeap might not be ready, but continuing...")
    
    print()
    
    # Obtener todos los POIs
    pois = get_all_pois()
    
    if not pois:
        print("  ⚠️  No POIs found in Orion CB. Skipping seeding.")
        sys.exit(0)
    
    print()
    
    # Inyectar datos históricos
    success = seed_historical_data(pois)
    
    print("=" * 70)
    if success:
        print("  ✓ Historical data seeding completed successfully!")
    else:
        print("  ⚠️  Historical data seeding completed with issues.")
    print("=" * 70)
    print()


if __name__ == "__main__":
    main()
