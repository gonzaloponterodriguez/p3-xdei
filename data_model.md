# Modelo de Datos FIWARE (NGSI-LD)

Este proyecto se adhiere estrictamente a los modelos de datos de Smart Data Models para asegurar la estandarización y la interoperabilidad de las entidades NGSI-LD gestionadas por Orion Context Broker.

## Dominio: Tourism (Destinos Turísticos)

### 1. `TouristDestination`
Representa una ciudad, región o lugar genérico de destino turístico.
- **Uso:** Actúa como el nodo raíz geográfico. Todos los POIs, eventos y alquileres turísticos ocurren dentro de los límites de un `TouristDestination`.
- **Relaciones:** Contiene múltiples `PointOfInterest`, `Event`, `TouristRental`.

### 2. `TouristProfile`
Representa las características, preferencias y estado de un viajero (el "Solo Traveler").
- **Uso:** Almacena los intereses (arte, gastronomía, deportes), la ciudad de origen, la ciudad destino SICUE y la carrera del estudiante para el algoritmo de emparejamiento.
- **Relaciones:** Crea `TouristTrip` y `ConsumptionBehavior`. Se correlaciona con otros `TouristProfile` mediante el Backend de IA.
- **Atributos relevantes actuales:** `name`, `homeCity`, `hostCity`, `degree`, `interests`.

### 3. `ConsumptionBehavior`
Modeliza el comportamiento de consumo del turista (qué tipo de lugares frecuenta, cuánto gasta, horarios de actividad).
- **Uso:** Entrada fundamental para el motor de recomendación (Scikit-learn) y Llama 3 para personalizar los itinerarios.

### 4. `Event`
Eventos temporales (festivales, conciertos, exposiciones locales) de interés para el turista.
- **Uso:** Lugares de encuentro potenciales recomendados a perfiles afines.
- **Uso adicional (matching de eventos):** Se compara su contenido textual (`name`, `description`) con los `interests` del `TouristProfile` para calcular `match_score` personalizado.
- **Relación clave:** `atLocation` referencia un POI (`PointOfInterest`, `Museum`, `Beach`, `Plaza` o `Stadium`) y permite enriquecer la recomendación con datos de ubicación real.

### 5. `TouristRental`
Alojamiento turístico del usuario.
- **Uso:** Punto de partida para el cálculo de distancias y generación de itinerarios diarios en Leaflet.

### 6. `TouristTrip`
El itinerario o viaje planificado de un perfil turístico.
- **Uso:** Persiste el plan diario recomendado por la IA Generativa (Llama 3) de manera que se pueda cargar posteriormente.

---

## Dominio: Point of Interest (Puntos de Interés)

### 7. `PointOfInterest`
Entidad base para cualquier lugar de interés (restaurantes, monumentos, miradores).
- **Uso:** Incluye la localización (GeoJSON) y atributos dinámicos como `occupancy` (ocupación actual), actualizado continuamente vía el IoT Agent JSON a través de Mosquitto MQTT. Los atributos `location` y, cuando exista, `address`, contienen datos geográficos verificados y no simulados.

### 8. `Beach` & `Museum` (Subclases de POI)
Modelos específicos para playas y museos, que poseen atributos particulares.
- **Uso:** Se utilizan para filtrar recomendaciones y mostrar información detallada. Las playas se sitúan sobre la línea de costa real y los museos en suelo urbano verificable. El backend consultará QuantumLeap para prever cuánta gente hay en un museo en una hora específica, o las condiciones en una playa.

### 9. `Plaza` & `Stadium`
Subtipos geográficos utilizados como anclas reales para eventos y puntos de encuentro urbanos.
- **Uso:** Sirven como ubicaciones físicas verificadas para asociar `Event.atLocation` con un POI existente de la misma ciudad.

## Estrategia de Identificadores (URN)
Todos los identificadores seguirán el patrón estandarizado NGSI-LD:
`urn:ngsi-ld:<Entity_Type>:<ID_Unico>`
(ej. `urn:ngsi-ld:TouristProfile:001`, `urn:ngsi-ld:Beach:Barceloneta`)

## Esquema Actual de `TouristProfile`
La generación SICUE utiliza el siguiente shape de entidad:

```json
{
	"id": "urn:ngsi-ld:TouristProfile:SICUE00001",
	"type": "TouristProfile",
	"name": { "type": "Text", "value": "Ana López" },
	"homeCity": { "type": "Text", "value": "Sevilla" },
	"hostCity": { "type": "Text", "value": "Madrid" },
	"degree": { "type": "Text", "value": "Derecho" },
	"interests": { "type": "Array", "value": ["deporte", "lectura", "fiesta"] }
}
```

Este formato es el que consume el endpoint `GET /match/{user_id}` para calcular afinidades sociales.

## Esquema de Respuesta de Recomendación de Eventos
El endpoint `GET /recommend_events/{user_id}` devuelve una estructura orientada a frontend con ranking por afinidad:

```json
{
	"user_id": "urn:ngsi-ld:TouristProfile:SICUE00001",
	"hostCity": "Madrid",
	"events": [
		{
			"id": "urn:ngsi-ld:Event:madrid03",
			"name": "Hackathon Universitario en Biblioteca Central",
			"description": "Evento destacado en la ciudad.",
			"city": "Madrid",
			"address": "Calle Ejemplo 12",
			"location": { "type": "geo:json", "value": { "type": "Point", "coordinates": [-3.70, 40.41] } },
			"atLocation": "urn:ngsi-ld:PointOfInterest:madrid07",
			"match_score": 92,
			"poi": {
				"id": "urn:ngsi-ld:PointOfInterest:madrid07",
				"type": "PointOfInterest",
				"name": "Biblioteca Central",
				"city": "Madrid",
				"address": "Calle Ejemplo 12",
				"category": ["library"],
				"occupancy": 38,
				"capacity": 100,
				"location": { "type": "geo:json", "value": { "type": "Point", "coordinates": [-3.70, 40.41] } }
			}
		}
	]
}
```

Notas de contrato:
- `events` llega ordenado de mayor a menor `match_score`.
- `match_score` es un entero en rango 0-100.
- `poi` puede ser `null` si no se puede resolver el `atLocation`.

## Aprovisionamiento Inicial
Para inicializar el entorno con las entidades base (como `TouristDestination`, `Beach`, `Museum`, `Event` y `TouristProfile`) y prepararlas para la recepción de telemetría, se utiliza el script `scripts/provision_entities.py`. Este script carga instancias predefinidas que cumplen estrictamente con las estructuras arriba mencionadas y es **ejecutado automáticamente** al arrancar la plataforma mediante el comando `./services start`.

## Bootstrap SICUE
Además del aprovisionamiento base, `scripts/generate_sicue_profiles.py` crea y publica 50 `TouristProfile` por ciudad usando Faker. Después, `scripts/warmup_ml_engine.py` valida que la capa de matching esté operativa con los perfiles recién creados.
