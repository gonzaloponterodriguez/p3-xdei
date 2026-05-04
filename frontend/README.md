# SmartTourism Frontend

Frontend SPA construido con React + Vite + Tailwind para visualización geoespacial, perfil analítico y comunidad SICUE.

## Requisitos
- Node.js 18+
- Backend FastAPI corriendo en `http://localhost:8000`
- Embeddings semánticos cargados (lazy-loaded automáticamente por backend)

## Arranque local
```bash
npm install
npm run dev
```

## Scripts
- `npm run dev`: entorno de desarrollo.
- `npm run build`: build de producción.
- `npm run preview`: vista previa de build.
- `npm run lint`: comprobación ESLint.

## Estructura de vistas
- `MapView`: mapa nacional con POIs y eventos sobre Leaflet.
- `ProfileView`: panel de métricas y gráficas.
- `CommunityView`: recomendaciones sociales SICUE y recomendaciones de eventos personalizadas con embeddings semánticos.
- `DigitalTwin3DView`: hub social 3D con eventos y acompañantes calculados por embeddings.

## Integración API
Base URL por defecto:
- `VITE_API_URL` (si no está definida, usa `http://localhost:8000`).

Endpoints consumidos:
- `GET /pois`
- `GET /events`
- `GET /match/{user_id}` → devuelve `affinity` (0-1)
- `GET /recommend_events/{user_id}` → devuelve `match_score` (0-100)
- `GET /3d-social-hub/{user_id}` → datos para hub 3D

## ISSUE 15: Mejora del Motor de Recomendación

### Cambios en Embeddings Semánticos

El sistema de recomendaciones migrói de **TF-IDF** a **Sentence Transformers** (`paraphrase-multilingual-MiniLM-L12-v2`) para capturar afinidades conceptuales más allá de tokens comunes.

**Mejoras:**
- ✅ Resuelve "sparsity" (puntuaciones 0% → 15-100%)
- ✅ Entiende conceptos relacionados ("Rock" ≈ "Concierto")
- ✅ Cache de embeddings en disco para rendimiento
- ✅ Lazy-loading automático del modelo

**Impacto en UI:** Los badges de afinidad usan nuevos umbrales:

| Score | Color | Label |
|-------|-------|-------|
| >65% | Verde/Morado | "Alta afinidad 🔥" |
| 40-65% | Amarillo/Naranja | "Afinidad Media" |
| <40% | Gris | "Explora algo nuevo" |

Archivos modificados:
- `src/views/CommunityView.jsx` (MatchCard, EventCard)
- Lógica de similitud en backend (transparente al frontend)

## Nueva funcionalidad: Eventos Recomendados para Ti
`CommunityView` incorpora una sección horizontal de tarjetas de evento:
- Ordenadas por `match_score` descendente (0-100, basado en embeddings semánticos).
- Con nombre de evento, POI asociado y badge visual de afinidad.
- Matches altos (>65%) se resaltan con gradiente púrpura/esmeralda.

Acción principal por tarjeta:
- `Ver en el mapa`: navega a `/` y pasa un estado de ruta con `eventFocus`.
- `MapView` lee ese estado y centra la cámara en las coordenadas del evento con animación.

## UX esperada del flujo
1. Usuario entra en Comunidad.
2. Se cargan perfiles afines (embeddings semánticos) y eventos recomendados (cached embeddings).
3. Usuario ve badges de afinidad con nuevos umbrales (65/40).
4. Usuario pulsa `Ver en el mapa` en un evento.
5. La app abre mapa y enfoca el evento automáticamente.

## Documentación Técnica

Para detalles sobre el sistema de embeddings, cache y lazy-loading, consulta: **[EMBEDDING_SYSTEM.md](../EMBEDDING_SYSTEM.md)**
