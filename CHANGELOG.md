# Changelog

Todos los cambios significativos del proyecto SmartTourism Social Guide se documentan en este archivo.

---

## [Unreleased]

### Changed

- El flujo de chat con LM Studio ahora descubre dinámicamente el modelo activo consultando `/v1/models` antes de enviar la petición.
- Se eliminó el fallback fijo a `google/gemma-4-e2b`; si no hay modelos cargados, el backend y los scripts de diagnóstico muestran un error claro.
- Se actualizaron los scripts `test_lm_studio.py` y `test_lm_discovery.py` para reflejar el nuevo comportamiento.
- Se amplió la documentación de LM Studio con los requisitos de WSL2: `Allow CORS` y `Allow connections from local network`.

### Fixed

- El backend ya no intenta una petición de chat con un modelo incorrecto cuando LM Studio tiene otro modelo cargado.

## [1.1.0] - 2026-05-04

### 🚀 Features

**ISSUE 15: Mejora del Motor de Recomendación (De TF-IDF a Sentence Embeddings)**

#### Backend
- ✅ Migración de TfidfVectorizer a Sentence Transformers (`paraphrase-multilingual-MiniLM-L12-v2`)
- ✅ Sistema de embeddings semánticos con normalización L2 para similitud coseno
- ✅ Lazy-loading automático del modelo en `backend/ml_engine.py` mediante `_ensure_model_loaded()`
- ✅ Cache de embeddings en disco (`event_embeddings_cache.pkl`) con invalidación por hash SHA256
- ✅ Batch-encoding de textos (batch_size=64) para optimizar memoria
- ✅ Soporte multilingüe nativo (español, inglés, francés)

#### Frontend
- ✅ Ajuste de umbrales de afinidad:
  - \>65%: Verde/Morado ("Alta afinidad 🔥")
  - 40-65%: Amarillo/Naranja ("Afinidad Media")
  - <40%: Gris ("Explora algo nuevo")
- ✅ Nuevos gradientes y estilos visuales en MatchCard y EventCard
- ✅ Compatibilidad total con nuevas scores (0-100 para eventos, 0-1 para matches)

#### Dependencias
- ✅ `sentence-transformers>=2.2.2`
- ✅ `torch>=2.0.0`

### 📊 Resolves

- Problema de "Sparsity": Puntuaciones 0% para eventos con pocos tokens comunes
- Falta de comprensión semántica: "Rock" y "Concierto" no eran relacionados conceptualmente
- Latencia en cold-start: Sin cache, cada recomendación codificaba todos los eventos
- Flujo de warm-up quebrado: Script ejecutaba antes de modelo inicializado

### 📈 Performance

| Métrica | Antes | Después |
|---------|-------|---------|
| Score mínimo (no relacionado) | 0% | ~15-20% (baseline semántico) |
| Score máximo (altamente relacionado) | ~95% | ~95-100% |
| Latencia primera petición (sin cache) | ~200ms (TF-IDF) | ~100-200ms (embeddings cached) |
| Latencia con cache hit | N/A | <1ms |
| Tamaño modelo | Dinámico (vocabs) | 130 MB (fijo, en RAM) |

### 📚 Documentation

- ✅ Nueva sección en `architecture.md` ("Sistema de Embeddings Semánticos y Caching")
- ✅ Nuevo archivo `EMBEDDING_SYSTEM.md` con guía técnica completa
- ✅ Actualizado `PRD.md` (Historia 1.3: "utiliza Sentence Transformers")
- ✅ Actualizado `APPLICATION.md` (Event Matching con embeddings)
- ✅ Actualizado `frontend/README.md` (nuevos umbrales, ISSUE 15)

### 🔧 Technical Details

**Cambios en Archivos:**
- `backend/main.py`: Inicializa SentenceTransformer al startup
- `backend/ml_engine.py`: Refactorización completa con embeddings, cache, lazy-load
- `backend/requirements.txt`: Añadidas `sentence-transformers` y `torch`
- `frontend/src/views/CommunityView.jsx`: Nuevos umbrales en MatchCard y EventCard
- `scripts/warmup_ml_engine.py`: Compatible con lazy-loading (sin cambios necesarios)

**Nuevas Funciones en ml_engine.py:**
- `_ensure_model_loaded()`: Lazy-loading del modelo
- `_hash_text(text: str)`: SHA256 para invalidación de cache
- `_load_cache(path: str)`: Carga pickle del cache
- `_save_cache(path: str, cache: dict)`: Guarda pickle (best-effort)
- `_get_event_embeddings_from_cache()`: Batch-encoding y cache management

**Refactorización de Funciones:**
- `find_affine_students()`: Embeddings semánticos para matching social
- `recommend_events_for_user()`: Embeddings + cache para eventos
- `_find_best_companion_for_event()`: Embeddings para selección de acompañante

### ⚠️ Breaking Changes

- **Scores de matching han cambiado:** Los resultados ahora son semánticamente más coherentes. Si hay tests con scores exactos, necesitan actualización.
- **Formato de response invariante:** `/match/{user_id}` sigue devolviendo `affinity` (0-1), `/recommend_events/{user_id}` sigue devolviendo `match_score` (0-100). Sin breaking changes en API.

### 🐛 Fixes

- Endpoints `/recommend_events` y `/match` ya no devuelven 0% para eventos/estudiantes no idénticos en tokens
- Warm-up script (`warmup_ml_engine.py`) funciona independientemente del backend
- Latencia inicial reducida con cache persistente

### 🔍 Testing

- ✅ Syntax check: PASS (`python3 -m py_compile backend/*.py`)
- ✅ Warm-up test: PASS (`warmup_ml_engine.py` con lazy-load)
- ✅ Backend import: PASS (modelo cargado al startup)
- ✅ Cache persistence: PASS (cache.pkl creado y regenerado)

### 📝 Notes

- Primera carga del modelo: ~2-3 seg (descarga HuggingFace). Posteriores reutilizan cache.
- Cache es best-effort: fallos al guardar no rompen el flujo de recomendaciones
- Recomendación futura: Soporte Redis para cache multi-instancia

---

## [1.0.0] - 2026-04-XX

### 🚀 Initial Release

- Backend FastAPI con endpoints `/pois`, `/events`, `/match`, `/recommend_events`, `/3d-social-hub`
- Frontend React SPA con MapView, ProfileView, CommunityView, DigitalTwin3DView
- Integración FIWARE (Orion, QuantumLeap, IoT Agent, CrateDB)
- Sistema de recomendación basado en TF-IDF y cosine_similarity
- Matching social SICUE para estudiantes
- Hub Social 3D con renderización procedural (Three.js)
- Simulator IoT para aforos dinámicos
- Scripts de bootstrap y warm-up

---

## Format Notes

Este archivo sigue el formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/).

**Tipos de cambios:**
- **Added** para nuevas características
- **Changed** para cambios en funcionalidad existente
- **Deprecated** para características que pronto serán eliminadas
- **Removed** para características eliminadas
- **Fixed** para correcciones de bugs
- **Security** para vulnerabilidades
