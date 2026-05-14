# Smart Tourism SICUE Hub - Propuesta Técnica Final

## Objetivo Executivo
**"Smart Tourism SICUE Hub"** es una plataforma de recomendación social e inteligente diseñada para estudiantes de intercambio SICUE que desean maximizar su experiencia académica y social en ciudades destino. Integrando datos en tiempo real de IoT, modelos de predicción de multitudes (Machine Learning), embeddings semánticos (NLP), y visualización inmersiva 3D (Digital Twin), ofrecemos una solución integral que conecta a estudiantes con intereses similares, eventos relevantes y lugares sin aglomeraciones.

## Estado del Arte
Las aplicaciones turísticas actuales suelen ser estáticas y generalistas (TripAdvisor, Google Maps), sin ofrecer un enfoque centrado en el viajero solitario que busca no solo visitar lugares, sino también conectar con otras personas y evitar aglomeraciones. Aunque existen plataformas de recomendación, pocas integran datos en tiempo real de IoT para la gestión de aforos, y aún menos utilizan Inteligencia Artificial generativa local (Ollama) junto con modelos predictivos (Scikit-learn) basados en estándares abiertos de datos (FIWARE). 

## Funcionalidades Principales
1. **Descubrimiento Inteligente**: Recomendación de POIs, Playas, Museos y Eventos basada en IA, ajustada a los intereses del usuario (`TouristProfile`).
2. **Social Matching**: Conexión algorítmica entre estudiantes SICUE con perfiles (`TouristProfile`) afines en la misma ciudad destino usando embeddings semánticos y similitud del coseno.
3. **Event Matching Personalizado**: Recomendación de eventos concretos para cada estudiante, usando embeddings semánticos (Sentence Transformers) y similitud coseno para capturar afinidades conceptuales más allá del matching lexical.
4. **Predicción de Aforos y Multitudes**: Estimación del nivel de ocupación en POIs mediante el análisis de datos históricos temporales y en tiempo real.
5. **Visor Geoespacial Avanzado**: Mapa interactivo 2D/3D inmersivo.

## Funcionalidades Detalladas
- **Gestión de Perfil de Viajero**: Creación y actualización de `TouristProfile`, capturando preferencias (arte, gastronomía, naturaleza).
- **Comunidad SICUE**: Vista social en frontend para descubrir perfiles afines, ver su afinidad y enviar solicitudes de conexión.
- **Eventos Recomendados para Ti**: Sección dedicada en `CommunityView` con tarjetas de eventos ordenadas por afinidad (`match_score`) y enlace directo al mapa.
- **Rutas Personalizadas**: Generación de itinerarios (`TouristTrip`) óptimos calculados dinámicamente y validados por un LLM (Llama 3).
- **Monitorización de Aforos**: Visualización del estado actual e histórico de aforos en un `PointOfInterest`, integrando dashboards en tiempo real con Grafana y ChartJS.
- **Alertas Contextuales**: Notificaciones cuando perfiles afines se dirigen al mismo evento o lugar, o si un destino planeado se congestiona repentinamente.
- **Gestión de Estancias**: Interacción con `TouristRental` para sincronizar las recomendaciones logísticas.

## Diagrama de Arquitectura
```mermaid
graph TD
    %% Frontend
    subgraph Frontend [Frontend Responsivo (React, Vite, Tailwind)]
        UI[App React / TailwindCSS]
        Map[Leaflet/OSM (Mapa Interactivo)]
        Charts[ChartJs (Mi Perfil)]
        Vis3D[ThreeJS (Opcional)]
    end

    %% Backend y Core
    subgraph Backend [Backend Python FastAPI]
        API[FastAPI Endpoints]
        AI[AI Engine - Scikit-learn / Pandas]
        LLM[Ollama Llama 3]
    end

    %% FIWARE y Datos
    subgraph FIWARE [Plataforma FIWARE]
        Orion[Orion Context Broker NGSI-LD]
        IoTA[IoT Agent JSON + Mosquitto]
        QL[QuantumLeap + CrateDB]
    end

    %% Sensores
    subgraph Sensores [Dispositivos IoT]
        Cams[Sensores de Aforo]
        Beacons[Balizas de Posicionamiento]
    end

    %% Relaciones
    Cams -->|MQTT/HTTP| IoTA
    Beacons -->|MQTT/HTTP| IoTA
    IoTA -->|Context Update| Orion
    Orion -->|Subscripción Histórica| QL
    
    UI <-->|REST API| API
    Map <-->|GeoJSON / Datos| API
    Charts <-->|Time Series Data| QL
    
    API <-->|NGSI-LD Queries| Orion
    API <-->|Time Series Queries| QL
    API <-->|Inferencia / ML| AI
    API <-->|Prompting| LLM
```

## Despliegue de Infraestructura y Backend
La infraestructura y el backend se levantan localmente de forma automatizada mediante el script `services`. Este script gestiona:
1. **Infraestructura FIWARE (Docker):** Levanta los contenedores interconectados (`docker-compose up -d`):
   - **FIWARE Orion Context Broker** (Puerto 1026) y **MongoDB** (Puerto 27017).
   - **IoT Agent JSON** (Puerto 4041) y **Mosquitto MQTT Broker** (Puertos 1883/9001).
   - **QuantumLeap** (Puerto 8668) y **CrateDB** (Puerto 4200) para históricos temporales.
   - **Grafana** (Puerto 3000) para visualización.
2. **Entorno Virtual y Dependencias:** Crea un entorno virtual de Python (`venv`) e instala las dependencias unificadas desde el `requirements.txt` global en la raíz del proyecto.
3. **Aprovisionamiento Automático:** Espera a que Orion esté operativo e inyecta los datos base automáticamente ejecutando `scripts/provision_entities.py`.
- **Bootstrap SICUE:** Genera y publica perfiles `TouristProfile` ficticios con `scripts/generate_sicue_profiles.py` y ejecuta un warm-up del motor ML con `scripts/warmup_ml_engine.py` (que lazy-load automáticamente el modelo de embeddings si no está inicializado).
5. **Backend FastAPI:** Inicia el servidor `uvicorn` en segundo plano en el puerto 8000.
6. **Simulador IoT:** Inicia automáticamente el `iot_simulator.py` en segundo plano para generar variaciones de aforo coherentes.
7. **Frontend:** El frontend (React/Vite) se ejecuta por separado con `npm run dev` en el directorio `frontend/`.

Para gestionar todo el ciclo de vida del backend e infraestructura, se utilizan los comandos:
- `./services start`: Levanta todo el entorno Docker, backend, y el simulador IoT.
- `./services stop`: Detiene contenedores, apaga el backend y el simulador IoT.
- `./services status`: Muestra el estado de los componentes y realiza un *Health Check* de bajo nivel de todos los puertos de FIWARE.

## Diagrama del Modelo de Datos
```mermaid
erDiagram
    TouristDestination ||--o{ PointOfInterest : "contiene"
    TouristDestination ||--o{ Beach : "contiene"
    TouristDestination ||--o{ Museum : "contiene"
    TouristDestination ||--o{ Event : "alberga"
    TouristDestination ||--o{ TouristRental : "ofrece"
    
    TouristProfile ||--o{ TouristTrip : "realiza"
    TouristProfile ||--o{ ConsumptionBehavior : "genera"
    
    TouristTrip ||--|{ PointOfInterest : "visita"
    TouristTrip ||--|{ Event : "incluye"
    TouristTrip }|--|| TouristDestination : "hacia"
    TouristTrip }|--|| TouristRental : "se aloja en"

    PointOfInterest {
        string id
        string category
        object location
        number occupancy
    }
    
    TouristProfile {
        string id
        string name
        array preferences
        object location
    }
    
    TouristTrip {
        string id
        date startDate
        date endDate
        string itinerary
    }
```

## Scripts de Utilidad
El proyecto incluye un conjunto de scripts en Python (dentro del directorio `scripts/`) para facilitar el desarrollo y las pruebas:
- **`provision_entities.py`**: Se encarga de inicializar el entorno creando las entidades NGSI-LD base en Orion Context Broker (ej. `TouristDestination`, `Beach`, `Museum`, `Event`, `TouristProfile`). También aprovisiona el Service Group y los dispositivos correspondientes en el IoT Agent. *Nota: Este script es ejecutado automáticamente por el script `./services start`.*
- **`generate_sicue_profiles.py`**: Genera 50 perfiles SICUE por ciudad con Faker y publica `TouristProfile` en Orion con los atributos `homeCity`, `hostCity`, `degree` e `interests`. *Nota: Se ejecuta automáticamente por el script `./services start` después del bootstrap nacional.*
- **`warmup_ml_engine.py`**: Comprueba que existen perfiles SICUE en Orion y ejecuta una inferencia de prueba sobre el motor de matching. Utiliza lazy-loading del modelo de embeddings si el backend no ha inicializado aún. *Nota: Se ejecuta automáticamente por el script `./services start` antes de levantar el backend.*
- **`iot_simulator.py`**: Simula el comportamiento de sensores físicos (cámaras o contadores de personas). Se conecta vía MQTT a Mosquitto y publica actualizaciones periódicas coherentes (random walk) cada 10 segundos de los niveles de ocupación (`occupancy`) de los lugares turísticos, permitiendo probar en tiempo real la ingesta de datos, que el mapa del frontend cambie sus colores dinámicamente y el registro histórico en QuantumLeap. *Nota: También es ejecutado automáticamente por `./services start`.*

## Frontend
La navegación principal expone cuatro vistas: `MapView`, `ProfileView`, `CommunityView` y `DigitalTwin3DView` (Hub Social 3D).
- **MapView**: mapas y POIs.
- **ProfileView**: métricas personales.
- **CommunityView**: consume `GET /match/{user_id}` y muestra tarjetas de estudiantes SICUE afines con botón de conexión.
- **Eventos Recomendados en Comunidad**:
    - Consume `GET /recommend_events/{user_id}` al cargar la vista.
    - Muestra tarjetas de evento con nombre, ubicación (POI asociado), porcentaje de afinidad y acción "Ver en el mapa".
    - Al pulsar "Ver en el mapa", navega a la vista de mapa y centra la cámara en las coordenadas del evento.
- **Hub Social 3D (F4 — `/3d-view`)**:
    - Consume el endpoint compuesto `GET /3d-social-hub/{user_id}`.
    - Renderiza los **4 mejores eventos recomendados** como edificios 3D procedimentales (Three.js) cuya geometría varía según el tipo de POI: cilindro para estadios, pilares para museos, cubo neón para bares, disco para plazas, etc.
    - El **color de cada edificio** interpola de verde (0% aforo) a rojo (100% aforo) reflejando la ocupación en tiempo real obtenida de Orion CB.
    - Junto a cada edificio se instancia una **figura "meeple"** (esfera + cono) representando al **Mejor Acompañante** para ese plan concreto, con una etiqueta flotante (CanvasTexture Sprite) que muestra el nombre y % de compatibilidad.
    - **Interacción**: click con Raycaster sobre un edificio o meeple activa un tween suave de cámara y un panel overlay con nombre del evento, aforo, y pitch social: *"Ideal para ir con [Nombre]. ¡XX% de compatibilidad para este plan!"*.
