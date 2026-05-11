"""
generate_national_data.py (Versión Definitiva con Eventos Estudiantiles)
Genera ubicaciones reales a partir de CITY_ANCHORS y asigna eventos temáticos.
"""

import requests
import random
import math
import sys
import unicodedata
import time
from datetime import datetime, timedelta
from functools import lru_cache

# --- CONFIGURACIÓN ---
ORION_URL = "http://localhost:1026"
IOTA_URL = "http://localhost:4041"
BATCH_ENDPOINT = f"{ORION_URL}/v2/op/update"
BATCH_SIZE = 100
EVENTS_PER_CITY = 8 

HEADERS = {
    "fiware-service": "smarttourism",
    "fiware-servicepath": "/",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

# --- LISTA DE CIUDADES (14 Ciudades) ---
CITIES = [
    {"name": "Madrid", "lat": 40.4168, "lon": -3.7038},
    {"name": "Barcelona", "lat": 41.3851, "lon": 2.1734},
    {"name": "Valencia", "lat": 39.4699, "lon": -0.3763},
    {"name": "Bilbao", "lat": 43.2627, "lon": -2.9253},
    {"name": "Salamanca", "lat": 40.9701, "lon": -5.6635},
    {"name": "Sevilla", "lat": 37.3891, "lon": -5.9845},
    {"name": "Zaragoza", "lat": 41.6561, "lon": -0.8773},
    {"name": "Málaga", "lat": 36.7213, "lon": -4.4214},
    {"name": "Oviedo", "lat": 43.3614, "lon": -5.8593},
    {"name": "Granada", "lat": 37.1773, "lon": -3.5986},
    {"name": "Alicante", "lat": 38.3452, "lon": -0.4810},
    {"name": "La Coruña", "lat": 43.3623, "lon": -8.4115},
    {"name": "Santiago de Compostela", "lat": 42.8782, "lon": -8.5448},
    {"name": "Palma de Mallorca", "lat": 39.5696, "lon": 2.6502},
]

# --- DATOS REALES ---
CITY_ANCHORS = {
    "Madrid": {
        "Museum": ["Museo del Prado", "Museo Nacional Centro de Arte Reina Sofía"],
        "Plaza": ["Puerta del Sol", "Plaza Mayor"],
        "Stadium": ["Estadio Santiago Bernabéu"],
        "PointOfInterest": ["Palacio Real de Madrid", "Parque del Retiro"],
        "Library": ["Biblioteca Nacional de España", "Biblioteca Pública Municipal Eugenio Trías", "Biblioteca Regional de Madrid"],
        "University": ["Facultad de Ciencias de la Información UCM", "Facultad de Derecho UAM", "Campus de Cantoblanco"],
        "Bar": ["La Venencia", "Casa Paco", "Teatro Kapital"]
    },
    "Barcelona": {
        "Museum": ["Museu Picasso", "Museu Nacional d'Art de Catalunya"],
        "Plaza": ["Plaça de Catalunya", "Plaça Reial"],
        "Stadium": ["Camp Nou"],
        "Beach": ["Platja de la Barceloneta"],
        "PointOfInterest": ["Sagrada Família", "Parc Güell"],
        "Library": ["Biblioteca de Catalunya", "Biblioteca Jaume Fuster"],
        "University": ["Facultat de Geografia i Història UB", "Campus Nord UPC"],
        "Bar": ["Cervecería Catalana", "Razzmatazz"]
    },
    "Valencia": {
        "Museum": ["Museo Fallero", "L'Umbracle"],
        "Plaza": ["Plaza del Ayuntamiento"],
        "Stadium": ["Estadio de Mestalla"],
        "Beach": ["Platja de la Malva-rosa"],
        "PointOfInterest": ["Ciudad de las Artes y las Ciencias", "Mercado Central de Valencia"],
        "Library": ["Biblioteca Pública Valencia", "Biblioteca Universitat de València"],
        "University": ["Facultat d'Economia UV", "Campus de Vera UPV"],
        "Bar": ["La Cervecería Española", "Taberna del Toro"]
    },
    "Bilbao": {
        "Museum": ["Museo Guggenheim Bilbao", "Museo de Bellas Artes de Bilbao"],
        "Plaza": ["Plaza Moyúa"],
        "Stadium": ["San Mamés Stadium"],
        "PointOfInterest": ["Casco Viejo de Bilbao", "Mercado de La Ribera"],
        "Library": ["Biblioteca Municipal de Bidebarrieta", "Biblioteca Universidad de Deusto"],
        "University": ["Facultad de Economía y Empresa UPV/EHU", "Campus de Bilbao Universidad de Deusto"],
        "Bar": ["Café Iruña", "Bar Charly"]
    },
    "Salamanca": {
        "Museum": ["Casa Lis", "Centro Documental de la Memoria Histórica"],
        "Plaza": ["Plaza Mayor"],
        "Stadium": ["Estadio Helmántico"],
        "PointOfInterest": ["Catedral Nueva de Salamanca", "Casa de las Conchas"],
        "Library": ["Biblioteca General Histórica de la Universidad de Salamanca", "Biblioteca Pública del Estado en Salamanca"],
        "University": ["Facultad de Filología Universidad de Salamanca", "Facultad de Comunicación UPSA"],
        "Bar": ["Café Novelty", "Camelot"]
    },
    "Sevilla": {
        "Museum": ["Archivo General de Indias", "Museo de Bellas Artes de Sevilla"],
        "Plaza": ["Plaza de España", "Plaza Nueva"],
        "Stadium": ["Estadio Ramón Sánchez-Pizjuán"],
        "PointOfInterest": ["Real Alcázar de Sevilla", "Torre del Oro"],
        "Library": ["Biblioteca Pública del Estado Infanta Elena", "Biblioteca de la Universidad de Sevilla"],
        "University": ["Facultad de Filología Universidad de Sevilla", "Campus UPO"],
        "Bar": ["El Rinconcillo", "Sala Custom"]
    },
    "Zaragoza": {
        "Museum": ["Museo Pablo Gargallo", "CaixaForum Zaragoza"],
        "Plaza": ["Plaza del Pilar"],
        "Stadium": ["Estadio de La Romareda"],
        "PointOfInterest": ["Basílica de Nuestra Señora del Pilar", "Palacio de la Aljafería"],
        "Library": ["Biblioteca de Aragón", "Biblioteca María Moliner"],
        "University": ["Facultad de Filosofía y Letras Universidad de Zaragoza", "Campus Río Ebro"],
        "Bar": ["El Tubo de Zaragoza", "Bodegas Almau"]
    },
    "Málaga": {
        "Museum": ["Museo Picasso Málaga", "Centre Pompidou Málaga"],
        "Plaza": ["Plaza de la Constitución"],
        "Stadium": ["Estadio La Rosaleda"],
        "Beach": ["Playa de la Malagueta"],
        "PointOfInterest": ["Alcazaba de Málaga", "Catedral de Málaga"],
        "Library": ["Biblioteca Provincial Cánovas del Castillo", "Biblioteca General Universidad de Málaga"],
        "University": ["Facultad de Derecho Universidad de Málaga", "Campus de Teatinos"],
        "Bar": ["El Pimpi", "Antigua Casa de Guardia"]
    },
    "Oviedo": {
        "Museum": ["Museo de Bellas Artes de Asturias"],
        "Plaza": ["Plaza del Fontán", "Plaza de la Catedral"],
        "Stadium": ["Estadio Carlos Tartiere"],
        "PointOfInterest": ["Campo de San Francisco", "Catedral de Oviedo"],
        "Library": ["Biblioteca de Asturias Ramón Pérez de Ayala", "Biblioteca de Humanidades Emilio Alarcos Llorach"],
        "University": ["Campus del Cristo Universidad de Oviedo", "Campus de Llamaquique"],
        "Bar": ["Calle Gascona", "Tierra Astur"]
    },
    "Granada": {
        "Museum": ["Museo de la Alhambra", "Parque de las Ciencias"],
        "Plaza": ["Plaza Nueva", "Plaza Bib-Rambla"],
        "Stadium": ["Estadio Nuevo Los Cármenes"],
        "PointOfInterest": ["Alhambra", "Mirador de San Nicolás"],
        "Library": ["Biblioteca de Andalucía", "Biblioteca del Hospital Real"],
        "University": ["Facultad de Ciencias Universidad de Granada", "Campus de Cartuja UGR"],
        "Bar": ["Bar Los Diamantes", "Mae West Granada"]
    },
    "Alicante": {
        "Museum": ["Museo Arqueológico Provincial de Alicante"],
        "Plaza": ["Explanada de España"],
        "Stadium": ["Estadio José Rico Pérez"],
        "Beach": ["Platja del Postiguet", "Playa de San Juan"],
        "PointOfInterest": ["Castillo de Santa Bárbara", "Puerto de Alicante"],
        "Library": ["Biblioteca Pública del Estado en Alicante", "Biblioteca General Universidad de Alicante"],
        "University": ["Facultad de Filosofía y Letras Universidad de Alicante", "Campus de San Vicente del Raspeig"],
        "Bar": ["Barrio de Santa Cruz", "Marmarela"]
    },
    "La Coruña": {
        "Museum": ["Domus", "Casa de las Ciencias"],
        "Plaza": ["Praza de María Pita"],
        "Stadium": ["Estadio Municipal de Riazor"],
        "Beach": ["Praia de Riazor", "Praia do Orzán"],
        "PointOfInterest": ["Torre de Hércules", "Monte de San Pedro"],
        "Library": ["Biblioteca Provincial da Deputación da Coruña", "Biblioteca Municipal de Estudios Locais"],
        "University": ["Facultade de Informática UDC", "Campus de Elviña UDC"],
        "Bar": ["Cervecería Estrella Galicia", "Pelícano"]
    },
    "Santiago de Compostela": {
        "Museum": ["Museo do Pobo Galego"],
        "Plaza": ["Praza do Obradoiro", "Praza da Quintana"],
        "Stadium": ["Estadio San Lázaro"],
        "PointOfInterest": ["Catedral de Santiago de Compostela", "Mercado de Abastos de Santiago"],
        "Library": ["Biblioteca Pública Ánxel Casal", "Biblioteca Concepción Arenal"],
        "University": ["Facultade de Medicina USC", "Campus Sur USC"],
        "Bar": ["A Fuego Lento", "Sala Capitol"]
    },
    "Palma de Mallorca": {
        "Museum": ["Es Baluard"],
        "Plaza": ["Plaça Major"],
        "Stadium": ["Visit Mallorca Estadi"],
        "Beach": ["Platja de Palma", "Cala Major"],
        "PointOfInterest": ["Catedral de Palma", "Castell de Bellver"],
        "Library": ["Biblioteca Pública de Palma Can Sales", "Biblioteca Universitat Illes Balears"],
        "University": ["Facultat de Filosofia i Lletres UIB", "Campus UIB"],
        "Bar": ["Bar Bosch", "BCM Mallorca"]
    }
}

POI_DESCRIPTIONS = {
    "PointOfInterest": "Punto de interés turístico destacado.",
    "Plaza": "Plaza urbana y nodo de encuentro.",
    "Stadium": "Instalación deportiva.",
    "Museum": "Institución cultural.",
    "Beach": "Zona de baño.",
    "Library": "Biblioteca y sala de estudio.",
    "University": "Campus e instalación educativa.",
    "Bar": "Bar, pub o zona de ocio y esparcimiento.",
}

# --- LISTAS DE EVENTOS TEMÁTICOS ---
EVENT_NAMES_GENERAL = ["Festival Cultural", "Mercado Local", "Concierto", "Ruta Turística", "Exposición", "Feria Gastronómica"]
EVENT_NAMES_STUDENT = ["Hackathon Universitario", "Grupo de Estudio Colectivo", "Tándem de Idiomas", "Feria de Empleo SICUE", "Charla de Orientación", "Torneo de E-Sports"]
EVENT_NAMES_BAR = ["Fiesta Erasmus/SICUE", "Noche de Trivial", "Concierto Indie Local", "Cata de Cervezas Artesanales", "Afterwork Universitario"]


# --- FUNCIONES DE LIMPIEZA ---
def slugify(name: str) -> str:
    return (name.replace(" ", "").replace("á","a").replace("é","e").replace("í","i")
            .replace("ó","o").replace("ú","u").replace("ñ","n").replace("Á","A")
            .replace("É","E").replace("Í","I").replace("Ó","O").replace("Ú","U")
            .replace("Ñ","N").replace("ü","u").replace("(","").replace(")","")
            .replace(",","").replace("'","").replace("-",""))

def sanitize_text(value: str) -> str:
    if not value: return ""
    normalized = unicodedata.normalize("NFKC", str(value))
    for char in ["'", '"', "<", ">", "=", ";", "(", ")"]:
        normalized = normalized.replace(char, "")
    return normalized.replace("\n", " ").replace("\r", " ")

# --- GENERACIÓN DE FECHAS REALISTAS PARA EVENTOS ---
def generate_event_dates(event_name: str) -> tuple:
    """
    Generate realistic start/end dates for events distributed over next 90 days.
    Returns (startDate, endDate) as ISO 8601 strings.
    
    Duration varies by event type:
      - Hackathon, Feria, Exposición, Mercado: 1-2 días (daytime)
      - Concierto, Fiesta, Torneo, Afterwork, Erasmus: 3-5h at night (21:00-02:00)
      - Grupo de Estudio, Tándem, Charla, Orientación: 2h daytime
      - Ruta Turística, Festival, Cata: 1 day (11:00-20:00)
    """
    base = datetime.now()
    days_offset = random.randint(1, 90)
    start = base + timedelta(days=days_offset)

    # Event category detection by keyword
    multi_day = ["Hackathon", "Feria", "Exposición", "Mercado"]
    night_event = ["Concierto", "Fiesta", "Torneo", "Afterwork", "Erasmus"]
    short_event = ["Grupo de Estudio", "Tándem", "Charla", "Orientación"]

    if any(k in event_name for k in multi_day):
        # Multi-day event: 10:00 start, 1-2 days duration
        start = start.replace(hour=10, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=random.randint(1, 2))
        end = end.replace(hour=18, minute=0)  # Ends at 18:00 on last day
    elif any(k in event_name for k in night_event):
        # Night event: 21:00-02:00 window, 3-5 hours
        start = start.replace(hour=random.randint(21, 23), minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=random.randint(3, 5))
    elif any(k in event_name for k in short_event):
        # Short event: 10:00-18:00 window, 2 hours
        start = start.replace(hour=random.randint(10, 16), minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=2)
    else:
        # Generic event: 11:00-20:00 window, 2-4 hours
        start = start.replace(hour=random.randint(11, 18), minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=random.randint(2, 4))

    fmt = "%Y-%m-%dT%H:%M:%S"
    return start.strftime(fmt), end.strftime(fmt)

# --- GEOCODING INTELIGENTE (Mejorado para Facultades y Campus) ---
@lru_cache(maxsize=512)
def geocode_anchor(query: str, city_name: str, fb_lat: float, fb_lon: float) -> dict:
    OSM_CITIES = {
        "La Coruña": "A Coruña",
        "Valencia": "València",
        "Alicante": "Alacant",
        "Palma de Mallorca": "Palma"
    }
    search_city = OSM_CITIES.get(city_name, city_name)
    
    # 1. LIMPIEZA: Quitamos palabras y siglas que confunden al buscador
    clean_query = query.split(",")[0].strip()
    clean_query = clean_query.replace("Biblioteca Pública Municipal de ", "Biblioteca ")
    clean_query = clean_query.replace("Biblioteca Pública Municipal ", "Biblioteca ")
    clean_query = clean_query.replace("Biblioteca Pública ", "Biblioteca ")
    clean_query = clean_query.replace("Biblioteca de la ", "Biblioteca ")
    
    # Quitamos siglas universitarias comunes
    siglas = [" UDC", " UCM", " UAM", " UB", " UPC", " UV", " UPV/EHU", " UPV", " UPSA", " UPO", " UGR", " USC", " UIB"]
    for sigla in siglas:
        clean_query = clean_query.replace(sigla, "")
    
    # 2. ESTRATEGIA DE BÚSQUEDA EN DOS FASES
    queries_to_try = [
        f"{clean_query}, {search_city}, España", # Intento 1: Búsqueda estricta en la ciudad
        f"{clean_query}, España"                 # Intento 2: Búsqueda nacional (ideal para Campus a las afueras)
    ]
    
    for q in queries_to_try:
        time.sleep(0.9) # Pausa para respetar los límites de Nominatim
        try:
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "jsonv2", "limit": 1},
                headers={"User-Agent": "SmartTourismGeo_UDC/3.0"},
                timeout=10,
            )
            if resp.status_code == 200 and resp.json():
                item = resp.json()[0]
                return {
                    "lat": float(item["lat"]),
                    "lon": float(item["lon"]),
                    "address": item.get("display_name", q)
                }
        except Exception:
            continue # Si este intento falla, pasa al siguiente
            
    # 3. FALLBACK CON JITTER (Si todo falla, va al centro pero disperso)
    jitter_lat = random.uniform(-0.008, 0.008)
    jitter_lon = random.uniform(-0.008, 0.008)
    
    return {
        "lat": fb_lat + jitter_lat, 
        "lon": fb_lon + jitter_lon, 
        "address": f"{query} (Ubicación Aproximada)"
    }
# --- GENERADORES ---
def generate_entities_for_city(city: dict) -> list:
    entities = []
    slug = slugify(city["name"])
    anchors = CITY_ANCHORS.get(city["name"], {})

    poi_counter = 1
    pois_creados = []

    TYPE_TO_CATEGORY = {
        "Museum": ["museum"],
        "Beach": ["beach"],
        "Plaza": ["plaza"],
        "Stadium": ["stadium"],
        "PointOfInterest": ["landmark"],
        "Library": ["library"],
        "University": ["university"],
        "Bar": ["bar", "nightlife"]
    }

    # --- PROCESAR CITY_ANCHORS ---
    for etype, places in anchors.items():
        for place_name in places:
            geo = geocode_anchor(place_name, city["name"], city["lat"], city["lon"])

            entity_type = "PointOfInterest" if etype in ["Library", "University", "Bar"] else etype

            poi = {
                "id": f"urn:ngsi-ld:{entity_type}:{slug}{poi_counter:02d}",
                "type": entity_type,
                "name": {"type": "Text", "value": sanitize_text(place_name)},
                "description": {"type": "Text", "value": POI_DESCRIPTIONS.get(etype, "")},
                "city": {"type": "Text", "value": sanitize_text(city["name"])},
                "address": {"type": "Text", "value": sanitize_text(geo["address"])},
                "occupancy": {"type": "Number", "value": random.randint(0, 100)},
                "capacity": {"type": "Number", "value": random.choice([50, 100, 200, 500])},
                "category": {"type": "Array", "value": TYPE_TO_CATEGORY.get(etype, ["other"])},
                "location": {
                    "type": "geo:json",
                    "value": {
                        "type": "Point",
                        "coordinates": [round(geo["lon"], 6), round(geo["lat"], 6)]
                    }
                }
            }
            entities.append(poi)
            pois_creados.append(poi)
            poi_counter += 1

    # --- GENERAR EVENTOS TEMÁTICOS ASIGNADOS A LOS POIs ---
    if pois_creados:
        for i in range(EVENTS_PER_CITY):
            poi_destino = random.choice(pois_creados)
            categorias_poi = poi_destino.get("category", {}).get("value", [])
            
            # Elegir nombre del evento según dónde ocurra
            if "library" in categorias_poi or "university" in categorias_poi:
                nombre_evento = random.choice(EVENT_NAMES_STUDENT)
            elif "bar" in categorias_poi or "nightlife" in categorias_poi:
                nombre_evento = random.choice(EVENT_NAMES_BAR)
            else:
                nombre_evento = random.choice(EVENT_NAMES_GENERAL)

            # Generate realistic start/end dates for the event
            nombre_evento_completo = f"{nombre_evento} en {sanitize_text(poi_destino['name']['value'])}"
            start_date, end_date = generate_event_dates(nombre_evento)

            entities.append({
                "id": f"urn:ngsi-ld:Event:{slug}{i+1:02d}",
                "type": "Event",
                "name": {"type": "Text", "value": sanitize_text(nombre_evento_completo)},
                "description": {"type": "Text", "value": "Evento destacado en la ciudad."},
                "city": {"type": "Text", "value": sanitize_text(city["name"])},
                "address": {"type": "Text", "value": poi_destino["address"]["value"]},
                "startDate": {"type": "DateTime", "value": start_date},
                "endDate": {"type": "DateTime", "value": end_date},
                "atLocation": {"type": "Relationship", "value": poi_destino["id"]},
                "location": {"type": "geo:json", "value": poi_destino["location"]["value"]}
            })

    return entities 

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Generar datos nacionales de ciudades y POIs.")
    parser.add_argument("--dry-run", action="store_true", help="Generar entidades sin enviar a Orion (solo mostrar resumen).")
    parser.add_argument("--preview", type=int, metavar="N", help="Mostrar preview de N POIs por ciudad antes de enviar.")
    parser.add_argument("--city", type=str, metavar="CITY", help="Procesar solo una ciudad específica.")
    args = parser.parse_args()

    print("Iniciando Ingesta Limpia de Datos (14 Ciudades con Bibliotecas, Universidades y Bares)...")

    if not args.dry_run:
        try:
            requests.get(f"{ORION_URL}/version", timeout=5)
        except Exception:
            print("✗ Orion CB no disponible. Arranca los contenedores primero.")
            sys.exit(1)

    all_entities = []
    city_stats = {}
    
    cities_to_process = CITIES
    if args.city:
        cities_to_process = [c for c in CITIES if c["name"].lower() == args.city.lower()]
        if not cities_to_process:
            print(f"✗ Ciudad no encontrada: {args.city}")
            sys.exit(1)
    
    for city in cities_to_process:
        entities = generate_entities_for_city(city)
        
        libs = sum(1 for e in entities if e["type"] == "PointOfInterest" and "library" in e.get("category", {}).get("value", []))
        unis = sum(1 for e in entities if e["type"] == "PointOfInterest" and "university" in e.get("category", {}).get("value", []))
        bars = sum(1 for e in entities if e["type"] == "PointOfInterest" and "bar" in e.get("category", {}).get("value", []))
        others = len([e for e in entities if e["type"] != "Event"]) - libs - unis - bars
        
        city_stats[city["name"]] = {
            "libraries": libs,
            "universities": unis,
            "bars": bars,
            "other_pois": others,
            "events": sum(1 for e in entities if e["type"] == "Event"),
            "total": len(entities)
        }
        
        status_str = f" → {city['name']}: {libs} lib, {unis} uni, {bars} bar, {others} otros POIs, {city_stats[city['name']]['events']} events"
        print(status_str)
        
        if args.preview and args.preview > 0:
            pois = [e for e in entities if e["type"] == "PointOfInterest"][:args.preview]
            for poi in pois:
                cat_str = ", ".join(poi.get("category", {}).get("value", []))
                print(f"     - {poi['name']['value']}: [{cat_str}] @ {poi['location']['value']['coordinates']}")
        
        all_entities.extend(entities)

    print("\n" + "="*60)
    print("RESUMEN DE GENERACIÓN POR CIUDAD:")
    print("="*60)
    total_libs = total_unis = total_bars = 0
    for city_name in sorted(city_stats.keys()):
        stats = city_stats[city_name]
        print(f"{city_name:25} | Lib:{stats['libraries']:2d} | Uni:{stats['universities']:2d} | Bar:{stats['bars']:2d} | Otros:{stats['other_pois']:2d} | Eventos:{stats['events']:2d}")
        total_libs += stats['libraries']
        total_unis += stats['universities']
        total_bars += stats['bars']
    
    print("="*60)
    print(f"TOTALES: Bibliotecas={total_libs}, Universidades={total_unis}, Bares={total_bars}")
    print(f"Total de entidades generadas: {len(all_entities)}")
    
    if args.dry_run:
        print("\n✓ Modo --dry-run: Entidades generadas pero NO enviadas a Orion.")
        return

    # --- ENVÍO A ORION ---
    total = len(all_entities)
    n_batches = math.ceil(total / BATCH_SIZE)

    for i in range(0, total, BATCH_SIZE):
        batch = all_entities[i : i + BATCH_SIZE]
        resp = requests.post(BATCH_ENDPOINT, headers=HEADERS, json={"actionType": "append", "entities": batch})
        if resp.status_code == 204:
            print(f" ✓ Lote {(i // BATCH_SIZE) + 1}/{n_batches} enviado con éxito ({len(batch)} entidades).")
        else:
            print(f" ✗ Error en lote: {resp.status_code} - {resp.text[:100]}")

    print(f"\n¡Terminado! Total en Orion: {total} entidades.")

if __name__ == "__main__":
    main()