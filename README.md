# Smart Tourism SICUE Hub
### *La plataforma inteligente para estudiantes de intercambio que buscan experiencias sin aglomeraciones*

---

## 🌟 Visión del Proyecto

**"Smart Tourism SICUE Hub"** es la plataforma definitiva para estudiantes de intercambio SICUE que desean transformar su experiencia de movilidad académica en una aventura social, inteligente y sin aglomeraciones. 

Combinamos:
- ✨ **Recomendaciones geolocalizadas** impulsadas por IA
- 📊 **Predicción de multitudes** en tiempo real
- 👥 **Conexión social** entre perfiles afines
- 🏙️ **Visualización inmersiva 3D** de eventos y lugares

Una comunidad global de estudiantes que comparten no solo ciudad destino, sino también intereses, carreras y valores.

---

## 🎯 Funcionalidades Core

### 1. 🗺️ Mapa Nacional Interactivo (14 Ciudades)
- **Geocoding Inteligente**: Ubicación precisa de 14 ciudades españolas con dispersión espacial (Jitter)
- **POIs en Tiempo Real**: Playas, museos y eventos sincronizados con datos de aforo en vivo
- **Actualización Dinámica**: Los marcadores cambian de color (Verde → Amarillo → Rojo) según ocupación
- **Zoom Inteligente**: Al seleccionar una ciudad, el mapa ajusta automáticamente el nivel de zoom
- **Tecnología**: React-Leaflet + OpenStreetMap (OSM)

### 2. 📈 Predicción de Aforo (Histórico vs. Predicción)
- **Gráficas de Tendencia**: Visualización de ocupación histórica y predicción futura
- **Datos en Tiempo Real**: Integración con sensores IoT simulados que actualizan cada 10 segundos
- **Modelos ML**: Scikit-learn para regresión temporal y predicción de picos de ocupación
- **Series Históricas**: Almacenamiento en CrateDB a través de QuantumLeap (FIWARE)
- **Interfaz**: ChartJS en la vista "Mi Perfil"

### 3. 🤖 Smart Matchmaking (Recomendación Social Inteligente)
- **Similitud Semántica**: Embeddings multilingües (Sentence-Transformers) para capturar afinidades conceptuales
- **Algoritmo Basado en IA**: Similitud coseno normalizada entre perfiles SICUE
- **Criterios de Matching**: 
  - Ciudad origen (homeCity)
  - Carrera universitaria (degree)
  - Intereses personales (interests)
  - Ciudad destino (hostCity)
- **Resultados Ordenados**: Recomendaciones clasificadas por afinidad (0-100%)
- **Privacidad**: Visualización segura sin ubicaciones exactas

### 4. 🌐 Social Hub 3D (Vista Inmersiva de Eventos)
- **Gemelos Digitales 3D**: Representación procedural de los 4 mejores eventos recomendados
  - 📊 Cilindros para estadios
  - 🏛️ Pilares para museos
  - 🍾 Cubos neón para bares
  - 💫 Discos para plazas
- **Color Dinámico**: Interpolación verde (0% aforo) → rojo (100% aforo)
- **Mejor Acompañante**: Figuras meeple con etiquetas flotantes mostrando % de compatibilidad
- **Interactividad**: Click con Raycaster → Panel overlay con pitch social
- **Tecnología**: Three.js + WebGL

### 5. 🤖 Asistente Virtual de IA (ChatWidget)
- **Disponible en Flotante**: Accesible desde cualquier vista de la plataforma (esquina inferior derecha)
- **Conversación Natural**: Preguntas sobre eventos, POIs, recomendaciones y planificación
- **Contexto Inteligente**: Utiliza datos del usuario actual y de la ciudad destino
- **Respuestas Semánticas**: Powered by **LM Studio + Modelo LLM local** (Llama 3, Mistral, Gemma)
- **Privacidad**: Cero datos enviados a servidores externos (LLM completamente local)
- **Idioma**: Multilingüe (español, inglés, etc.)
- **⚠️ REQUISITO CRÍTICO**: **LM Studio debe estar ejecutándose en puerto 1234 con un modelo cargado**

### 6. 📋 Eventos Recomendados Personalizados
- **Búsqueda Semántica**: NLP avanzado que entiende conceptos, no solo palabras clave
- **Match Score**: Porcentaje de compatibilidad basado en intereses del usuario
- **Enlace al Mapa**: Botón "Ver en el mapa" que centra automáticamente la cámara
- **Información Completa**: Nombre, ubicación (POI), tipo de evento, horario

---

## 🚀 Guía de Ejecución

### Requisitos Previos
- Docker & Docker Compose
- Python 3.9+
- Node.js 18+
- npm
- **⚠️ LM Studio** (CRÍTICO para el Asistente Virtual)
  - Descargar desde: https://lmstudio.ai/
  - Debe tener un modelo cargado (Gemma 2B, Mistral 7B, Llama, etc.)
  - Ejecutar en puerto 1234 (por defecto)
  - Para WSL2: habilitar CORS y "Allow connections from local network"

### Instalación Rápida (One-Command Setup)

```bash
# ⚠️ PASO 0 (IMPORTANTE): Configurar LM Studio PRIMERO
#    1. Descargar desde https://lmstudio.ai/
#    2. Abrir LM Studio
#    3. Buscar y descargar un modelo (ej. Gemma 2B, Mistral 7B, Llama 3.1)
#    4. Esperar a que descargue (5-30 minutos según modelo)
#    5. Ir a pestaña "Developer" → "Start Server"
#    6. Verificar que está en puerto 1234
#    7. Para WSL2: Settings → "Allow CORS" ON + "Allow local network" ON

# 1. Clonar el repositorio
git clone https://github.com/gonzaloponterodriguez/p3-xdei.git
cd p3-xdei

# 2. Levantar toda la infraestructura (FIWARE + Backend + IoT Simulator)
./services start

# 3. En otra terminal, instalar dependencias del frontend e iniciar Vite
cd frontend
npm install
npm run dev

# ✅ Acceder a la aplicación
# Frontend: http://localhost:5173/
# Backend: http://localhost:8000/
# Orion CB: http://localhost:1026/
# Grafana: http://localhost:3000/
# CrateDB: http://localhost:4200/
# LM Studio (debe estar corriendo): http://localhost:1234/
```

### Comandos Útiles

```bash
# Verificar estado de todos los servicios
./services status

# Detener toda la infraestructura
./services stop

# Ver logs del backend
tail -f backend.log

# Ver logs del frontend
tail -f frontend.log

# Ver logs del simulador IoT
tail -f simulator.log
```

### Scripts de Utilidad

```bash
# Generar datos históricos de ocupación (seed inicial)
python3 scripts/seed_historical_occupancy.py

# Generar perfiles SICUE ficticios
python3 scripts/generate_sicue_profiles.py

# Calentar (warm-up) el motor ML antes de ejecutar backend
python3 scripts/warmup_ml_engine.py

# ⚠️ VERIFICAR CONECTIVIDAD CON LM STUDIO (crucial)
python3 test_lm_studio.py
```

### Flujo Típico de Usuario

1. **Acceder a la plataforma**: http://localhost:5173/
2. **Ver el Mapa Nacional**: Observar las 14 ciudades con POIs en tiempo real
3. **Consultar Aforo de Lugares**: Ver gráficas de predicción en "Mi Perfil"
4. **Descubrir Comunidad SICUE**: Navegar a "Comunidad" para ver perfiles compatibles
5. **Recibir Recomendaciones de Eventos**: Ver tarjetas de eventos ordenados por afinidad
6. **Explorar Hub Social 3D**: Presionar F4 o navegar a `/3d-view` para inmersión total
7. **Chatear con el Asistente IA**: Abrir el ChatWidget flotante (esquina inferior derecha) para preguntas y recomendaciones

### ⚠️ Verificación de LM Studio (CRÍTICO)

Si el Asistente Virtual no funciona, ejecutar:

```bash
# Probar conectividad con LM Studio
python3 test_lm_studio.py

# Debería mostrar:
# ✓ PASS  Connectivity
# ✓ PASS  Model Discovery
# ✓ PASS  Direct Chat
```

**Si falla**, revisar:
1. ✓ LM Studio está abierto y ejecutando servidor en puerto 1234
2. ✓ Un modelo está cargado (no aparece "no model loaded")
3. ✓ Si usas WSL2: CORS y "Allow local network" habilitados en LM Studio
4. ✓ El backend puede alcanzar LM Studio (no hay firewall bloqueando puerto 1234)
5. ✓ Leer [LM_STUDIO_SETUP.md](LM_STUDIO_SETUP.md) para instrucciones detalladas

---

## 🛠️ Stack Tecnológico

> ⚠️ **IMPORTANTE**: Para que el **Asistente Virtual** funcione correctamente, **DEBE tener LM Studio ejecutando en el puerto 1234 con un modelo cargado**. Ver [LM_STUDIO_SETUP.md](LM_STUDIO_SETUP.md).

### Frontend
- **React** 18+ - Interfaz de usuario reactiva
- **Vite** - Build tool ultrarrápido
- **Tailwind CSS** - Diseño responsivo y utility-first
- **Leaflet + React-Leaflet** - Mapeo interactivo
- **Three.js** - Visualización 3D inmersiva
- **ChartJS + react-chartjs-2** - Gráficas de tendencias
- **Lucide React** - Iconografía moderna

### Backend
- **Python 3.9+** - Lenguaje principal
- **FastAPI** - Framework web asincrónico
- **Scikit-learn** - Machine Learning (matching, predicción)
- **Sentence-Transformers** - Embeddings semánticos multilingües
- **Pandas & NumPy** - Análisis y manipulación de datos
- **GeoPandas** - Operaciones geoespaciales
- **Requests** - Cliente HTTP para APIs externas
- **LM Studio + LLM Local** - Asistente Virtual de IA
  - ⚠️ **REQUISITO**: LM Studio debe estar ejecutando en `http://localhost:1234`
  - ⚠️ **REQUISITO**: Debe haber un modelo LLM cargado en LM Studio
  - Modelos soportados: Llama 3, Mistral, Gemma, etc.

### Infraestructura FIWARE (Docker)
- **Orion Context Broker** - Gestor central de contexto NGSI-LD
- **MongoDB** - Base de datos documental para Orion
- **IoT Agent JSON** - Adaptador MQTT → NGSI-LD
- **Eclipse Mosquitto** - Broker MQTT
- **QuantumLeap** - Motor de series temporales
- **CrateDB** - Base de datos columnar para históricos
- **Grafana** - Visualización y monitoreo

### DevOps
- **Docker & Docker Compose** - Orquestación de contenedores
- **uvicorn** - Servidor ASGI para FastAPI
- **npm** - Gestor de dependencias Node.js

---

## 📊 Arquitectura General

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Smart Tourism SICUE Hub                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  IoT Sim (Random Walk) → Mosquitto → IoT Agent → Orion CB          │
│         ↓                                           ↓               │
│  Aforo Actualizado          QuantumLeap → CrateDB (Series)         │
│                                ↓                                    │
│                            Backend FastAPI                         │
│                         ✓ Embeddings (NLP)                         │
│                         ✓ Social Matching (ML)                     │
│                         ✓ Event Recommendation                     │
│                         ✓ Occupancy Trends                         │
│                         ✓ LM Studio Integration                    │
│                                ↓                                    │
│                    Frontend (React + Vite)                         │
│              ✓ MapView (Leaflet)                                   │
│              ✓ CommunityView (Tarjetas)                            │
│              ✓ ProfileView (ChartJS)                               │
│              ✓ DigitalTwin3DView (Three.js)                        │
│              ✓ ChatWidget (LM Studio)                              │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔌 Endpoints Principales

### Exploración
- `GET /pois` - Obtener todos los POIs (playas, museos, etc.)
- `GET /events` - Obtener eventos activos

### Recomendaciones Inteligentes
- `GET /match/{user_id}` - Obtener perfiles SICUE compatibles
- `GET /recommend_events/{user_id}` - Eventos recomendados por afinidad
- `GET /occupancy_trend/{poi_id}` - Tendencia de aforo histórica + predicción

### Experiencia Inmersiva
- `GET /3d-social-hub/{user_id}` - Datos para Hub Social 3D (4 mejores eventos + acompañante ideal)

### Chat & Asistente Virtual ⚠️
- `POST /chat` - Enviar mensaje al Asistente Virtual (requiere LM Studio en puerto 1234)
  ```json
  {
    "message": "¿Qué eventos hay en Barcelona?",
    "user_id": "sicue_123"
  }
  ```

### Interacción
- `POST /tourist/checkin` - Registrar entrada en un lugar (simulación QR)

---

## 📚 Documentación Adicional

Para información más detallada, consultar:
- [README.md](README.md) - Guía principal (este archivo)
- [PRD.md](PRD.md) - Product Requirements Document (Historias de Usuario)
- [architecture.md](architecture.md) - Arquitectura técnica profunda
- [APPLICATION.md](APPLICATION.md) - Propuesta técnica ejecutiva
- [EMBEDDING_SYSTEM.md](EMBEDDING_SYSTEM.md) - Sistema de embeddings semánticos
- **[LM_STUDIO_SETUP.md](LM_STUDIO_SETUP.md) - ⚠️ CONFIGURACIÓN DEL ASISTENTE VIRTUAL (CRÍTICO)**
- [data_model.md](data_model.md) - Modelo de datos FIWARE
- [CHANGELOG.md](CHANGELOG.md) - Historial de cambios y versiones

---

## 🎓 Fichas Técnicas por Funcionalidad

### Smart Matchmaking (Similitud Coseno)
```
Algoritmo: Similitud Coseno Normalizada
Criterios: homeCity, hostCity, degree, interests
Modelo: Embeddings multilingües (Sentence-Transformers)
Rendimiento: <50ms para 50 perfiles
```

### Event Recommendation (NLP Semántico)
```
Modelo: paraphrase-multilingual-MiniLM-L12-v2
Dimensionalidad: 384D embeddings
Métrica: Similitud Coseno Normalizada
Cache: File-based (.pkl) con invalidación SHA256
Latencia: 100-200ms para 10 eventos
```

### Occupancy Prediction (Time Series)
```
Algoritmo: Regresión Temporal (Scikit-learn)
Datos: QuantumLeap + CrateDB
Horizonte: 24-48 horas adelante
Validación: RMSE < 5% ocupación
```

### Asistente Virtual (LM Studio Integration)
```
Interfaz: ChatWidget en esquina inferior derecha
Motor: LM Studio + LLM local (OpenAI-compatible API)
Modelos: Llama 3, Mistral 7B, Gemma 2B, etc.
Latencia: <2s por respuesta (depende del modelo)
Privacidad: 100% local (sin datos externos)
```

---

## 📄 Licencia

Este proyecto está bajo licencia [MIT/Apache 2.0]. Consultar `LICENSE.md` para más detalles.

---

## 🔗 Repositorio Oficial

Código fuente, documentación técnica y actualizaciones disponibles en:

**GitHub: https://github.com/gonzaloponterodriguez/p3-xdei.git**

```bash
# Clonar repositorio
git clone https://github.com/gonzaloponterodriguez/p3-xdei.git

# Navegar al directorio
cd p3-xdei

# Seguir guía de ejecución arriba
./services start
```

---

## ⭐ Roadmap Futuro

- [ ] Autenticación OAuth 2.0 (integración con universidades)
- [ ] Historial de visitas y guardar "favoritos"
- [ ] Notificaciones push en tiempo real
- [ ] Integración con Google Calendar
- [ ] Soporte Redis para cache distribuido
- [ ] **Asistente Virtual mejorado:**
  - [ ] Memoria de conversación persistente
  - [ ] Integración directa de contexto de evento en respuestas
  - [ ] Soporte multi-modal (voz + texto)
  - [ ] Análisis de sentimiento en preguntas
- [ ] Análisis de sentimiento en reseñas de eventos
- [ ] Recomendaciones de rutas multi-día optimizadas
- [ ] Aplicación móvil nativa (React Native)
- [ ] Panel administrativo para gestión de eventos/POIs
- [ ] Analytics y dashboards avanzados

---

**Desarrollado con ❤️ para estudiantes SICUE en busca de conexión, comunidad e inteligencia geoespacial.**

*Última actualización: Mayo 2026*
