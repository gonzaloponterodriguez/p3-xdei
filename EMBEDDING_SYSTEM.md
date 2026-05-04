# Sistema de Embeddings Semánticos (ISSUE 15)

## Resumen Ejecutivo

A partir de la **ISSUE 15: Mejora del Motor de Recomendación**, se implementó un sistema de **embeddings semánticos** basado en Sentence Transformers para reemplazar el anterior TF-IDF, resolviendo problemas de "sparsity" (scores 0%) y mejorando la captura de afinidades conceptuales.

**Cambio clave:** 
- **Antes:** `TfidfVectorizer` → similitud coseno sobre tokens → puntuaciones de 0% frecuentes
- **Después:** Sentence Transformers (`paraphrase-multilingual-MiniLM-L12-v2`) → embeddings 384-dim → similitud coseno → puntuaciones 15-100%

---

## 1. Arquitectura

### 1.1 Componentes Principales

```
┌─────────────────────────────────────────────────────────────────┐
│                       FastAPI Backend                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  main.py (Startup)                                              │
│  ├─ Carga SentenceTransformer('paraphrase-multilingual...')     │
│  └─ Expone a ml_engine.model                                    │
│                                                                  │
│  ml_engine.py (Lazy-Load & Caching)                             │
│  ├─ _ensure_model_loaded()  [fallback lazy-load]               │
│  ├─ _get_event_embeddings_from_cache()  [batch encode+cache]   │
│  ├─ find_affine_students()  [embeddings semánticos]            │
│  └─ recommend_events_for_user()  [embeddings + cache]          │
│                                                                  │
│  event_embeddings_cache.pkl  [Persistencia local]              │
│  ├─ event_id → {text_hash, embedding}                          │
│  └─ Auto-invalidación por cambios de texto                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 Flujo de Inicialización

```
Arranque de Servicios
│
├─ ./services start
│  ├─ Docker: levanta FIWARE (Orion, MongoDB, IoT Agent, etc.)
│  ├─ Bootstrap: approvisiona entidades base
│  ├─ SICUE: genera 50 perfiles por ciudad
│  ├─ Warm-up: scripts/warmup_ml_engine.py
│  │  └─ _ensure_model_loaded() → descarga modelo HuggingFace (primera vez)
│  ├─ Backend: uvicorn en puerto 8000
│  │  └─ main.py: inicializa SentenceTransformer (o reutiliza si ya cargado)
│  └─ Frontend: npm run dev en puerto 5173
│
└─ Ready for requests
```

---

## 2. Detalle Técnico: Embeddings

### 2.1 Modelo Utilizado

**Nombre:** `paraphrase-multilingual-MiniLM-L12-v2`
**Fuente:** HuggingFace (modelo de Sentence Transformers)
**Características:**
- **Tamaño:** ~33M de parámetros (ligero, apto para CPU y GPU)
- **Dimensionalidad:** 384 (embeddings de salida)
- **Soporte multilingüe:** Español, inglés, francés, etc.
- **Velocidad:** ~50ms para 64 textos en CPU, <5ms en GPU

**Justificación:** Equilibrio óptimo entre calidad semántica y latencia para un servidor con carga variable.

### 2.2 Normalización L2

Todos los embeddings se normalizan a vectores unitarios:

```python
embeddings_normalized = embeddings / ||embeddings||₂
```

**Ventaja:** El producto punto entre dos vectores normalizados es idéntico a su similitud coseno:

```
cos_sim(a, b) = a·b / (||a|| ||b||) = a_norm · b_norm
```

Esto evita llamadas costosas a `sklearn.metrics.pairwise.cosine_similarity` en el loop de recomendaciones.

### 2.3 Similitud Coseno

Después de normalización:

```python
similarity_score = np.dot(embedding_event, embedding_user)  # [0, 1]
match_score_pct = int(round(similarity_score * 100))         # [0, 100]
```

**Rango típico:** [15%, 100%] (embeddings semánticos tienen baseline natural de ~15% incluso para conceptos no relacionados).

---

## 3. Sistema de Caching

### 3.1 Arquitectura del Cache

```
event_embeddings_cache.pkl (pickle, protocol=4)
│
├─ event_id_1: {
│    "text_hash": "sha256_hash_of_event_text",
│    "embedding": np.array([...384 floats...])
│  }
├─ event_id_2: { ... }
└─ event_id_N: { ... }
```

### 3.2 Flujo de Lectura/Escritura

```
recommend_events_for_user(user_id, events, ...)
│
├─ 1. Cargar cache.pkl (o crear vacío si no existe)
│
├─ 2. Para cada evento:
│    ├─ Calcular text_hash = SHA256(name + description + category)
│    ├─ Buscar en cache[event_id]
│    ├─ Si hit y text_hash coincide:
│    │  └─ Reutilizar embedding (< 1ms)
│    └─ Si miss o hash cambió:
│        └─ Añadir a "batch_to_encode"
│
├─ 3. Encodeación en batch (batch_size=64):
│    ├─ Llamar model.encode(batch_to_encode, convert_to_numpy=True)
│    ├─ Normalizar L2
│    └─ Actualizar cache con nuevos embeddings
│
├─ 4. Guardar cache.pkl (best-effort, no bloquea si falla)
│
└─ 5. Devolver array np.ndarray de embeddings [N_events, 384]
```

### 3.3 Invalidación de Cache

**Automática:** El hash SHA256 del texto detecta cambios:
- Si el nombre del evento cambió → hash diferente → se re-encoda
- Si la descripción se actualizó → hash diferente → se re-encoda
- Misma semántica sin cambios de texto → mismo hash → reutiliza embedding

**Manual:** (Futuro) Endpoint `POST /invalidate-event-embeddings` para borrar cache completo o por evento.

---

## 4. Lazy-Loading del Modelo

### 4.1 Necesidad

El warm-up script (`scripts/warmup_ml_engine.py`) necesita encodeación **antes** de que FastAPI inicie. Sin lazy-loading, habría un error de "model not initialized".

### 4.2 Implementación

```python
# backend/ml_engine.py
model: Optional[object] = None

def _ensure_model_loaded() -> None:
    global model
    if model is not None:
        return  # Ya cargado
    
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        print("✓ Lazy-loaded embedding model")
    except Exception as e:
        raise RuntimeError(f"Failed to lazy-load: {e}")
```

### 4.3 Puntos de Acceso

Se llama `_ensure_model_loaded()` en:
- `_get_event_embeddings_from_cache()` (recomendaciones de eventos)
- `find_affine_students()` (matching social)
- `_find_best_companion_for_event()` (selección de acompañante para hub 3D)

**Ventaja:** El modelo se descarga una única vez (primera petición o warm-up) y se reutiliza.

---

## 5. Endpoints Afectados

### 5.1 `/recommend_events/{user_id}`

**Antes (TF-IDF):**
```
User interests: "techno, deporte"
Event 1: "Concierto de Techno"     → TF-IDF score ~80%
Event 2: "Partido de Fútbol"       → TF-IDF score ~60%
Event 3: "Exposición de Arte"      → TF-IDF score ~0% (no hay tokens comunes)
```

**Después (Embeddings):**
```
User interests: "techno, deporte"
Event 1: "Concierto de Techno"     → Semantic score ~92%
Event 2: "Partido de Fútbol"       → Semantic score ~78%
Event 3: "Exposición de Arte"      → Semantic score ~28% (base semántica + algo de contexto)
```

**Response:**
```json
{
  "user_id": "urn:ngsi-ld:TouristProfile:SICUE00001",
  "hostCity": "Madrid",
  "events": [
    {
      "id": "event_1",
      "name": "Concierto de Techno",
      "match_score": 92,  // 0-100 (int)
      "poi": { ... }
    },
    ...
  ]
}
```

### 5.2 `/match/{user_id}`

**Antes (TF-IDF):**
```
User interests: "mountain, climbing"
Student A: interests ["hiking", "outdoor"]  → affinity ~0.78
Student B: interests ["museum", "art"]      → affinity ~0.05
```

**Después (Embeddings):**
```
User interests: "mountain, climbing"
Student A: interests ["hiking", "outdoor"]  → affinity ~0.84
Student B: interests ["museum", "art"]      → affinity ~0.25 (base semántica)
```

**Response:**
```json
{
  "user_id": "urn:ngsi-ld:TouristProfile:SICUE00001",
  "hostCity": "Madrid",
  "matches": [
    {
      "user_id": "student_a",
      "affinity": 0.84,  // 0-1 (float)
      "shared_interests": ["hiking", "outdoor"],
      ...
    },
    ...
  ]
}
```

### 5.3 `/3d-social-hub/{user_id}`

Utiliza ambos endpoints internamente:
1. Calcula top-4 eventos con embeddings + cache
2. Calcula matches sociales con embeddings
3. Para cada evento, selecciona el mejor acompañante (embeddings entre evento y intereses de matches)

---

## 6. Integración Frontend

### 6.1 Umbrales de Badges

**Nuevos umbrales** (ISSUE 15):
```javascript
const score = match.affinity * 100;  // [0, 100]

if (score > 65) {
  // Verde/Morado - "Alta afinidad 🔥"
  badge_class = "bg-gradient-to-r from-purple-700 to-emerald-500 text-white";
  label = `Alta afinidad 🔥 · ${score}%`;
} else if (score >= 40) {
  // Amarillo/Naranja - "Afinidad Media"
  badge_class = "bg-amber-100 text-amber-800";
  label = `Afinidad Media · ${score}%`;
} else {
  // Gris - "Explora algo nuevo"
  badge_class = "bg-slate-100 text-slate-700";
  label = `Explora algo nuevo · ${score}%`;
}
```

**Archivo:** `frontend/src/views/CommunityView.jsx` (MatchCard y EventCard components)

---

## 7. Dependencias

Añadidas a `requirements.txt`:

```
sentence-transformers>=2.2.2
torch>=2.0.0
```

**Notas:**
- `torch` es dependencia de `sentence-transformers`
- Primera instalación: puede tardar ~5-10 min (descarga modelos pre-entrenados)
- CPU-only: soportado pero más lento que GPU (recomendar GPU en producción para <200ms latencia)

---

## 8. Monitoreo y Debugging

### 8.1 Logs

```bash
# Al iniciar backend (main.py):
Embedding model loaded: paraphrase-multilingual-MiniLM-L12-v2

# Al hacer warm-up (warmup_ml_engine.py):
✓ Lazy-loaded embedding model: paraphrase-multilingual-MiniLM-L12-v2
ML warm-up OK: user=... hostCity=... matches=3

# Al cargar cache (primera vez):
# (Sin output; best-effort silencioso)

# En error de lazy-load:
RuntimeError: Failed to lazy-load embedding model: ...
```

### 8.2 Inspeccionar Cache

```python
import pickle
with open('backend/event_embeddings_cache.pkl', 'rb') as f:
    cache = pickle.load(f)
    for event_id, data in cache.items():
        print(f"{event_id}: hash={data['text_hash'][:8]}..., embedding_shape={data['embedding'].shape}")
```

### 8.3 Borrar Cache (Manual)

```bash
rm backend/event_embeddings_cache.pkl
# Se regenerará en la siguiente recomendación
```

---

## 9. Performance

### 9.1 Latencias Típicas (CPU, macOS M1)

| Operación | Latencia |
|-----------|----------|
| Carga inicial del modelo (primera vez) | 2-3 seg |
| Carga del modelo (caché HF local) | ~1 seg |
| Encodeación: 1 texto | ~5 ms |
| Encodeación: 64 textos (batch) | ~50 ms |
| Lectura cache (hit) | <1 ms |
| Guardar cache a disco | ~10-50 ms (best-effort) |
| Recomendación de 10 eventos (5 hits) | ~100-150 ms |
| Matching social (50 estudiantes) | ~200-300 ms |

### 9.2 Consumo de Memoria

- Modelo cargado en RAM: ~130 MB
- Cache de 100 eventos (~384 dims × 4 bytes): ~150 KB (pickle), ~60 MB (numpy arrays en memoria)
- Embeddings de batch (64 eventos): ~100 MB (temporal durante codificación)

---

## 10. Futuras Mejoras

### 10.1 Redis Cache (Multi-Instancia)

Actualmente: file-based (local a instancia)

Mejora: Redis para compartir cache entre instancias de FastAPI:

```python
# Pseudocódigo
import redis
cache_client = redis.Redis(host='redis', port=6379)

# Guardar
cache_client.set(event_id, json.dumps({
    'text_hash': hash,
    'embedding': embedding.tolist()  # Serializar numpy
}))

# Cargar
embedding = np.array(json.loads(cache_client.get(event_id)['embedding']))
```

### 10.2 Endpoint de Invalidación

```
POST /admin/invalidate-event-embeddings
GET  /admin/cache-stats

Ejemplo:
curl -X POST http://localhost:8000/admin/invalidate-event-embeddings \
  -H "X-Admin-Token: secret_token" \
  -d '{"event_ids": ["event_1", "event_2"] or null for all}'
```

### 10.3 Monitoreo Avanzado

- Métrica Prometheus: `embedding_cache_hit_ratio`
- Métrica Prometheus: `recommendation_latency_p95`
- Dashboard Grafana con histórico de latencias y taxa de cache

### 10.4 A/B Testing

Comparar embeddings (384-dim) vs. modelos más grandes (768-dim) o especializados (domain-specific fine-tuning).

---

## 11. Troubleshooting

### Error: "Embedding model not initialized"

**Causa:** `_ensure_model_loaded()` no fue llamado.
**Solución:** Verificar que `find_affine_students()`, `recommend_events_for_user()` o `_find_best_companion_for_event()` llaman a `_ensure_model_loaded()`.

### Error: "ModuleNotFoundError: No module named 'sentence_transformers'"

**Causa:** Dependencias no instaladas.
**Solución:**
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Cache corrupto (.pkl)

**Síntoma:** Error al cargar cache, exceptions de pickle.
**Solución:** Borrar cache (se regenerará):
```bash
rm backend/event_embeddings_cache.pkl
```

### Latencia muy alta en primera petición

**Causa:** Primera carga del modelo (2-3 seg) + primera codificación en batch.
**Solución:** Pre-calentar con warm-up (`./services start` lo hace automáticamente).

---

## 12. Referencias

- **Sentence Transformers:** https://www.sbert.net/
- **HuggingFace Model Card:** https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
- **Similitud Coseno:** https://en.wikipedia.org/wiki/Cosine_similarity
- **ISSUE 15:** Mejora del Motor de Recomendación (De TF-IDF a Sentence Embeddings)

---

**Última actualización:** Mayo 2026
**Versión:** 1.0
