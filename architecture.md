# Arquitectura del Sistema - Smart Tourism SICUE Hub

La arquitectura de **Smart Tourism SICUE Hub** está diseñada en torno a la plataforma FIWARE de estándares abiertos, un potente backend de IA en Python, y una interfaz frontend moderna y reactiva. Esta arquitectura garantiza flujos de datos en tiempo real, escalabilidad horizontal y una experiencia de usuario inteligente y personalizada.

## Diagrama de Flujo de Datos: IoT → FIWARE → IA → Visualización

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        IoT SIM & FIWARE STACK                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  IoT Sim           Mosquitto      IoT Agent         Orion CB     CrateDB   │
│  ──────             ──────        ──────            ──────       ────────  │
│   ↓                  ↓              ↓                 ↓            ↓        │
│ [Sensores]→ [MQTT Broker] → [JSON to NGSI-LD] → [Context Store]→[TimeSeries]│
│ Aforo 45%           |              |                 |            |         │
│ Aforo 48%           └──────────────┘  [Subscripción]│   ←─────────┘         │
│ Aforo 52%                                │           │                     │
│                           QuantumLeap (Series Históricas)                  │
│                                   ↑                                        │
│                                   │ [Time Series API]                      │
│                                   │                                        │
└───────────────────────────────────┼────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
        ┌───────────▼──────────┐      ┌────────────▼─────────┐
        │   Backend FastAPI    │      │  ML Engine Pipeline  │
        │   ───────────────    │      │  ─────────────────   │
        │ • /pois              │      │ • Embeddings         │
        │ • /events            │      │   (Sentence-Trans)   │
        │ • /match/{user_id}   │      │ • Social Matching    │
        │ • /recommend_events  │      │ • Event Matching     │
        │ • /3d-social-hub     │      │ • Occupancy Trends   │
        │ • LLM Ollama (Llama3)│      │ • Scikit-learn       │
        │                      │      │ • Caching Layer      │
        └──────────────────────┘      └──────────────────────┘
                    │
        ┌───────────┴───────────┐
        │                       │
        │  REST API (8000)      │
        │                       │
    ┌───▼──────────────────┐   │
    │   Frontend React     │   │
    │   ──────────────     │   │
    │ • MapView (Leaflet)  │   │
    │ • CommunityView      │   │
    │ • ProfileView        │   │
    │ • DigitalTwin3DView  │   │
    │   (Three.js)         │   │
    │ • Tailwind CSS       │   │
    └──────────────────────┘   │
                               │
                        [Visualización]
                        14 ciudades
                        Real-time sync
```

## 1. Capa de Adquisición de Datos (IoT)
- **Dispositivos Físicos / Simulados:** Sensores de presencia y cámaras en museos/playas que cuentan personas. En la fase de desarrollo, esto se emula mediante el script `scripts/iot_simulator.py`, el cual inyecta telemetría sintética periódicamente.
- **IoT Agent (MQTT/HTTP, Puerto 4041):** Traduce los protocolos nativos de los sensores al estándar NGSI-LD. Actualiza constantemente el atributo `occupancy` de las entidades `PointOfInterest`, `Beach` y `Museum` en el Orion Context Broker. Los dispositivos se registran inicialmente mediante el script `scripts/provision_entities.py` (ejecutado de forma automática por el script `./services start`).
- **Eclipse Mosquitto (MQTT Broker, Puertos 1883/9001):** Intermediario de mensajes entre los sensores IoT (o el simulador) y el IoT Agent.

## 2. Capa de Gestión de Contexto y Datos (FIWARE)
- **Orion Context Broker (NGSI-LD, Puerto 1026):** El núcleo de la aplicación. Almacena el estado *actual* de todas las entidades (perfiles, destinos, eventos, POIs). Toda consulta del backend en busca de datos del instante actual pasa por aquí.
- **MongoDB (Puerto 27017):** Base de datos documental subyacente que utiliza Orion Context Broker para persistir su estado.
- **QuantumLeap (Puerto 8668):** Subsistema para el almacenamiento de series temporales. Está suscrito a los cambios en Orion. Cada vez que cambia la ocupación de un POI, QuantumLeap guarda el dato con un sello de tiempo en su base de datos orientada a columnas (CrateDB).
- **CrateDB (Puerto 4200):** Base de datos de series temporales (orientada a columnas) utilizada por QuantumLeap para persistir el histórico.

## 3. Capa de Lógica de Negocio y AI (Backend - FastAPI)
El backend desarrollado en Python maneja toda la lógica compleja y expone una API REST para el frontend.
- **Integración FIWARE y Endpoints REST:** Usa requests (HTTP) para interactuar con Orion y QuantumLeap.
  - `GET /pois`: Obtiene el estado actual de los POIs (incluyendo `Museum` y `Beach`) desde Orion.
  - `GET /events`: Obtiene los eventos activos desde Orion.
   - `GET /occupancy_trend/{poi_id}`: consolida el estado actual del POI desde Orion con el histórico de QuantumLeap, fuerza el último punto del histórico a reflejar el aforo vigente y arranca la predicción desde ese mismo valor para mantener coherencia visual y matemática en la UI.
  - `POST /tourist/checkin`: Simula el escaneo de un QR por parte de un turista, registrando entidades `ConsumptionBehavior` y `TouristTrip` en Orion.
  - `GET /match/{user_id}`: Obtiene estudiantes SICUE afines en la misma ciudad destino.
  - `GET /recommend_events/{user_id}`: Obtiene eventos recomendados para el estudiante según similitud semántica entre intereses del perfil y contenido de cada evento, incluyendo `match_score` y datos del `PointOfInterest` asociado.
  - `GET /3d-social-hub/{user_id}`: Endpoint compuesto que agrega los 4 mejores eventos recomendados (embeddings semánticos), el aforo en tiempo real de cada POI (Orion CB), y el "Mejor Acompañante" para cada evento (comparación por embeddings entre texto del evento e intereses de los matches sociales).
- **Machine Learning (Scikit-learn, Pandas, GeoPandas):** 
  - *Social Matching:* Extrae `TouristProfile` de Orion y calcula similitud del coseno sobre `homeCity`, `hostCity`, `degree` e `interests` para recomendar estudiantes afines.
  - *Event Matching:* Filtra eventos por `hostCity` y calcula embeddings semánticos usando `paraphrase-multilingual-MiniLM-L12-v2` (Sentence Transformers). Compara el embedding del perfil (intereses) con el embedding del texto del evento mediante similitud coseno y normaliza `match_score` a 0-100%.
  - *Predicción de Aforo:* Extrae series históricas de QuantumLeap (mediante Pandas/GeoPandas) y utiliza modelos de regresión temporal (Scikit-learn) para predecir si un `Museum` estará abarrotado mañana a las 10:00 AM.
- **LLM Engine (Ollama - Llama 3):** Recibe datos estructurados (preferencias de usuario + predicciones de IA) y genera itinerarios de viaje semánticos y comprensibles (`TouristTrip`), que el backend formatea y devuelve al usuario.

### Sistema de Embeddings Semánticos y Caching (ISSUE 15)

**Motivación:** La anterior implementación con TF-IDF producía puntuaciones de 0% debido a "sparsity" (falta de tokens comunes) y no capturaba afinidades conceptuales (ej. "Rock" y "Concierto" no comparten tokens directos). 

**Solución Implementada:**

1. **Modelo de Embeddings:** Se utiliza `paraphrase-multilingual-MiniLM-L12-v2` (Sentence Transformers), un modelo ligero multilingüe (~33M params) que genera embeddings semánticos de 384 dimensiones. El modelo es cargado una única vez en memoria al arrancar FastAPI en `backend/main.py` y es accesible a `backend/ml_engine.py` como variable global.

2. **Lazy-Loading:** Si el backend no ha inicializado el modelo (ej. durante warm-up con `scripts/warmup_ml_engine.py`), la función `_ensure_model_loaded()` en `ml_engine.py` lo descarga y carga automáticamente desde HuggingFace. Esto permite que el warm-up sea independiente y no requiera coordinación con el arranque de FastAPI.

3. **Caching de Embeddings:**
   - Los embeddings de eventos se cachean en `backend/event_embeddings_cache.pkl` (serialización pickle, protocol=4 para máxima compatibilidad).
   - Cada entrada en el cache contiene: `{event_id: {"text_hash": hash_sha256(text), "embedding": np.array(...)}}`
   - El hash SHA256 del texto detecta cambios en eventos y invalida automáticamente el embedding cacheado si el texto cambió.
   - Al procesar eventos, la función `_get_event_embeddings_from_cache()` recupera embeddings del cache o encoda en batch (batch_size=64) los que faltan.
   - La persistencia es "best-effort": fallos al guardar el cache no rompen el flujo de recomendaciones.

4. **Normalización L2:** Todos los embeddings se normalizan a vectores unitarios, permitiendo que el producto punto (dot product) sea equivalente a la similitud coseno. Esto acelera cálculos:
   ```
   embeddings_normalized = embeddings / ||embeddings||₂
   similarity = embedding_user · embedding_event  (equivalente a cosine_similarity)
   ```

5. **Normalización de Scores:**
   - `/recommend_events/{user_id}` devuelve `match_score` en [0, 100] (int, redondeado).
   - `/match/{user_id}` devuelve `affinity` en [0, 1] (float de 4 decimales, para compatibilidad con frontend histórico).
   - Ambos usan similitud coseno normalizada, pero con escalas diferentes según contexto.

6. **Impacto de Distribución:** Los embeddings semánticos generan similitudes en rango [15-20%, 100%] incluso para conceptos no relacionados (baseline semántico). Esto resuelve el problema de sparsity del TF-IDF. Para indicar "alta afinidad", el frontend ajustó los umbrales:
   - \>65%: Verde/Morado ("Alta afinidad 🔥")
   - 40-65%: Amarillo/Naranja ("Afinidad Media")
   - <40%: Gris ("Explora algo nuevo")

**Archivos Afectados:**
- `backend/main.py`: Inicializa y expone el modelo al módulo `ml_engine`.
- `backend/ml_engine.py`: Lazy-loading, caching, normalización, similitud coseno. Funciones clave: `_ensure_model_loaded()`, `_get_event_embeddings_from_cache()`, `_hash_text()`, `_load_cache()`, `_save_cache()`.
- `frontend/src/views/CommunityView.jsx`: Badges ajustadas a nuevos umbrales (65/40).
- `requirements.txt`: Añadidas `sentence-transformers>=2.2.2` y `torch>=2.0.0`.

**Rendimiento:**
- Primera carga del modelo: ~2-3 seg (descarga HuggingFace, después en caché local).
- Codificación en batch: ~50ms para 64 textos de evento.
- Cache (hit): <1ms por evento.
- Flujo completo de recomendación (10 eventos, 5 hits de cache): ~100-200ms.

**Futuras Mejoras:**
- Soporte Redis para cache compartido en deployments multi-instancia.
- Endpoint admin `POST /invalidate-event-embeddings` para limpieza manual.
- Monitoreo de taxa de hit/miss de cache y latencias en producción.

## 4. Capa de Presentación (Frontend)
El cliente es una SPA (Single Page Application) responsiva desarrollada con **React, Vite y TailwindCSS**:
- **Visor Cartográfico (MapView):** Utiliza **React-Leaflet** con OpenStreetMap (OSM) para consumir el endpoint `/pois` del Backend (proveniente de Orion) y pintar playas, museos y otros POIs. Los marcadores cambian de color dinámicamente en tiempo real según el aforo.
- **Dashboard de Analytics (ProfileView):** Utiliza **ChartJS** y `react-chartjs-2` para leer previsiones y datos de consumo (`ConsumptionBehavior`), renderizando gráficas de tendencias de ocupación y gasto. En el futuro, se podrán embeber paneles de Grafana (Puerto 3000) leyendo de QuantumLeap.
- **Comunidad SICUE (CommunityView):** Consume `GET /match/{user_id}` para mostrar tarjetas con avatar, nombre, carrera, ciudad de origen, intereses y nivel de afinidad, además de acciones de conexión.
- **Eventos Recomendados (CommunityView):** Consume `GET /recommend_events/{user_id}` y renderiza una sección horizontal de tarjetas con icono, ubicación del POI, badge de afinidad y CTA "Ver en el mapa".
- **Enfoque de Evento en Mapa (MapView):** Recibe `location.state.eventFocus` desde `CommunityView` y ejecuta `flyTo` para centrar la cámara en el evento seleccionado.
- **Hub Social 3D (DigitalTwin3DView):** Consume `GET /3d-social-hub/{user_id}` y renderiza los 4 mejores eventos como edificios 3D procedimentales (geometría por tipo de POI), con color por aforo, figuras meeple de acompañante y panel interactivo con Raycaster.

## Flujo de Datos Típico (Ejemplo: Recomendación de Ruta)
1. El usuario abre la web; el **Frontend** pide una ruta para el día.
2. El **Backend (FastAPI)** pide a **Orion** el `TouristProfile` del usuario.
3. FastAPI consulta a **Orion** por los `Museum` y `Event` cercanos.
4. FastAPI consulta a **QuantumLeap** la predicción de aforos mediante **Scikit-learn/Pandas**.
5. FastAPI envía toda la info estructurada localmente a **Ollama (Llama 3)** mediante un prompt.
6. Llama 3 devuelve una ruta. FastAPI la crea en Orion como `TouristTrip`.
7. El **Frontend** muestra la ruta en **Leaflet**.

## Flujo de Datos Típico (Ejemplo: Comunidad SICUE)
1. `./services start` aprovisiona datos base, genera perfiles SICUE y ejecuta el warm-up del motor ML.
2. El usuario abre la vista `CommunityView`.
3. El Frontend llama a `GET /match/{user_id}` en el Backend.
4. FastAPI consulta a Orion los `TouristProfile` cargados.
5. El motor `ml_engine` calcula la similitud del coseno y devuelve recomendaciones ordenadas por afinidad.
6. `CommunityView` renderiza las tarjetas y permite iniciar una conexión.

## Flujo de Datos Típico (Ejemplo: Eventos Recomendados)
1. El usuario abre `CommunityView`.
2. El Frontend llama a `GET /recommend_events/{user_id}`.
3. FastAPI consulta `TouristProfile`, `Event` y POIs en Orion.
4. El motor de recomendaciones filtra eventos por ciudad destino y calcula `match_score` usando embeddings semánticos (Sentence Transformers) y similitud del coseno.
5. El backend devuelve la lista ordenada con datos del POI enlazado por `atLocation`.
6. El usuario pulsa "Ver en el mapa" en una tarjeta.
7. `MapView` recibe el foco del evento vía estado de ruta y centra la cámara en sus coordenadas.

## Flujo de Datos Típico (Ejemplo: Hub Social 3D)
1. El usuario abre la vista `DigitalTwin3DView` (ruta `/3d-view`).
2. El Frontend llama a `GET /3d-social-hub/{user_id}`.
3. FastAPI consulta `TouristProfile`, `Event` y POIs en Orion.
4. El motor ML calcula los 4 mejores eventos con `recommend_events_for_user()` (embeddings semánticos + cosine similarity).
5. Para cada evento, FastAPI obtiene el aforo actual del POI desde Orion y mapea su categoría a un tipo de edificio 3D.
6. FastAPI calcula los matches sociales con `find_affine_students()` y, para cada evento, selecciona al match más afín usando embeddings entre el texto del evento y los intereses de cada match.
7. El backend devuelve un JSON consolidado con 4 objetos que incluyen: datos del evento, tipo de edificio, porcentaje de aforo, y datos del mejor acompañante.
8. El frontend renderiza edificios procedimentales con Three.js, coloreados por aforo, con meeples y etiquetas flotantes.
9. Click con Raycaster activa tween de cámara y panel overlay con pitch social.
