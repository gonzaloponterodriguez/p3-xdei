# Product Requirements Document (PRD)

## Producto: Smart Tourism SICUE Hub

### 1. Visión del Producto
**"Smart Tourism SICUE Hub"** es la plataforma definitiva para estudiantes de intercambio SICUE que buscan transformar su experiencia de movilidad académica en una aventura social, inteligente y sin aglomeraciones. Combinamos recomendaciones geolocalizadas impulsadas por IA, predicción de multitudes en tiempo real, y conexión social entre perfiles afines para crear una comunidad global de estudiantes que comparten no solo ciudad destino, sino también intereses, carreras y valores.

### 2. Historias de Usuario y Criterios de Aceptación

#### Épica 1: Perfil y Social Matching
**Historia de Usuario 1.1:** Como viajero solitario, quiero crear un perfil con mis preferencias para recibir recomendaciones personalizadas.
- **Criterios de Aceptación:**
  - El sistema permite registrar un `TouristProfile` en el Orion Context Broker.
  - El usuario puede seleccionar múltiples categorías de interés (ej. cultura, fiesta, naturaleza).

**Historia de Usuario 1.2:** Como estudiante SICUE, quiero ver a otros perfiles compatibles en mi misma ciudad destino para proponer planes conjuntos.
- **Criterios de Aceptación:**
  - El backend (Python/FastAPI) expone `GET /match/{user_id}` y calcula un índice de similitud usando Scikit-learn (similitud del coseno) sobre `TouristProfile`.
  - El matching prioriza coincidencias en `homeCity`, `hostCity`, `degree` e `interests`.
  - El frontend muestra tarjetas de recomendaciones con avatar, carrera, ciudad de origen, intereses y nivel de afinidad.
  - Se mantiene la privacidad mostrando solo ciudad de origen, ciudad destino y atributos sociales, sin ubicación exacta.

**Historia de Usuario 1.3:** Como estudiante SICUE, quiero recibir eventos específicos recomendados según mis intereses para descubrir planes relevantes en mi ciudad destino.
- **Criterios de Aceptación:**
  - El backend expone `GET /recommend_events/{user_id}`.
  - El algoritmo utiliza Sentence Transformers (`paraphrase-multilingual-MiniLM-L12-v2`) para generar embeddings semánticos y calcula similitud coseno entre perfil y eventos, resolviendo problemas de "sparsity" y mejorando la comprensión conceptual (ej. "Rock" y "Concierto" son semánticamente relacionados).
  - Los embeddings de eventos se cachean en disco (file-based) con invalidación automática por hash de texto, mejorando latencia en arranques posteriores.
  - Solo se recomiendan eventos de la misma `hostCity` del usuario.
  - La respuesta devuelve eventos ordenados de mayor a menor afinidad con `match_score` en porcentaje (0-100).
  - Cada evento incluye los datos del `PointOfInterest` asociado mediante `atLocation`.

#### Épica 2: Exploración y Predicción de Multitudes
**Historia de Usuario 2.1:** Como usuario, quiero ver un mapa con los lugares de interés (playas, museos, etc.) para planificar mis visitas.
- **Criterios de Aceptación:**
  - El mapa se renderiza utilizando React-Leaflet y TailwindCSS en la SPA.
  - Los marcadores extraen datos de entidades `PointOfInterest`, `Beach`, y `Museum` a través del API de FastAPI (`/pois`).
  - El aforo de estos lugares se actualiza automáticamente (refresco periódico) y los marcadores cambian de color (Verde, Amarillo, Rojo) según la ocupación reportada por la simulación IoT coherente (random walk) desde `scripts/iot_simulator.py`.
  - Al seleccionar una ciudad concreta, el mapa hace zoom suficiente para inspeccionar footprints reales en OpenStreetMap y los popups muestran la dirección verificada cuando está disponible.

**Historia de Usuario 2.2:** Como viajero, quiero saber si un museo o playa estará muy concurrido antes de ir.
- **Criterios de Aceptación:**
  - Se muestra una gráfica (mediante ChartJS en la vista "Mi Perfil") que visualiza el `ConsumptionBehavior` (gasto por categoría y tiempo de visita).
  - El sistema muestra una predicción de aforo usando un modelo predictivo entrenado (Scikit-learn/Pandas) sobre datos históricos temporales.
  - La predicción se apoya en el ecosistema FIWARE ya levantado por `./services start` y en los datos históricos disponibles.
  - Visualización de tendencia predictiva de aforo: completada.

**Historia de Usuario 2.3:** Como estudiante SICUE, quiero ver una comunidad de perfiles afines en mi ciudad destino para conectar con facilidad.
- **Criterios de Aceptación:**
  - El frontend incluye una vista `CommunityView` accesible desde la navegación principal.
  - La vista consume `GET /match/{user_id}` y renderiza tarjetas con nombre, carrera, ciudad de origen, intereses y nivel de afinidad.
  - Cada tarjeta incluye una acción rápida de conexión con feedback inmediato en interfaz.
  - El usuario de prueba puede cargarse sin login mientras exista al menos un `TouristProfile` SICUE en Orion.

#### Épica 3: Rutas Inteligentes
**Historia de Usuario 3.1:** Como turista, quiero que la IA me sugiera un itinerario diario basado en mis gustos y evitando las horas de mayor aglomeración.
- **Criterios de Aceptación:**
  - Se envía un prompt complejo a Ollama (Llama 3) que incluye las preferencias del usuario, los eventos disponibles (`Event`) y la predicción de ocupación.
  - El sistema genera un `TouristTrip` guardado en FIWARE.
  - Se muestra el itinerario paso a paso en la interfaz de usuario.
  - El flujo de arranque prepara previamente los perfiles SICUE y el motor ML para que las recomendaciones estén listas al abrir la aplicación.

#### Épica 4: UX de Recomendación de Eventos
**Historia de Usuario 4.1:** Como usuario, quiero una sección visual de "Eventos Recomendados para Ti" dentro de Comunidad para consultar rápidamente planes afines.
- **Criterios de Aceptación:**
  - `CommunityView` incluye una sección horizontal con tarjetas de evento.
  - Cada tarjeta muestra icono de evento, nombre, ubicación (POI) y badge de afinidad (ej. "95% Match").
  - Los matches altos (>80%) se resaltan visualmente.

**Historia de Usuario 4.2:** Como usuario, quiero abrir un evento recomendado directamente en el mapa para ubicarme al instante.
- **Criterios de Aceptación:**
  - Cada tarjeta incluye el botón "Ver en el mapa".
  - Al pulsarlo, la aplicación navega a `MapView` y centra la cámara en las coordenadas del evento.
  - El flujo no requiere recargar manualmente la página ni seleccionar ciudad manualmente.

#### Hito de Calidad: Coherencia Geográfica Real
- La aplicación se considera validada cuando POIs, eventos y direcciones apuntan a ubicaciones físicas existentes y coherentes dentro de las 14 ciudades soportadas por el bootstrap actual.
- Los eventos deben quedar enlazados con `Event.atLocation` a un POI real de la misma ciudad.
- Las playas deben caer sobre costa real y los museos sobre tejido urbano verificable.
- Los perfiles SICUE deben generarse automáticamente y el endpoint de matching debe responder con recomendaciones en la misma ciudad destino.
