/* eslint-disable react/prop-types */
import { useEffect, useState, useCallback } from 'react';
import { useLocation } from 'react-router-dom';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import MarkerClusterGroup from 'react-leaflet-cluster';
import 'leaflet/dist/leaflet.css';
import 'react-leaflet-cluster/dist/assets/MarkerCluster.css';
import 'react-leaflet-cluster/dist/assets/MarkerCluster.Default.css';
import L from 'leaflet';
import { MapPin, Calendar, Layers, X, TrendingUp } from 'lucide-react';
import { renderToString } from 'react-dom/server';
import OccupancyChart from '../components/OccupancyChart';

// Solución para los iconos por defecto de Leaflet
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// Spain center — vista nacional
const DEFAULT_CENTER = [40.4168, -3.7038];
const DEFAULT_ZOOM = 6;
const API_BASE = 'http://localhost:8000';

const CITY_FOCUS = [
  { name: 'Madrid', lat: 40.4168, lon: -3.7038 },
  { name: 'Barcelona', lat: 41.3851, lon: 2.1734 },
  { name: 'Valencia', lat: 39.4699, lon: -0.3763 },
  { name: 'Bilbao', lat: 43.2627, lon: -2.9253 },
  { name: 'Salamanca', lat: 40.9701, lon: -5.6635 },
  { name: 'Sevilla', lat: 37.3891, lon: -5.9845 },
  { name: 'Zaragoza', lat: 41.6561, lon: -0.8773 },
  { name: 'Málaga', lat: 36.7213, lon: -4.4214 },
  { name: 'Oviedo', lat: 43.3614, lon: -5.8593 },
  { name: 'Granada', lat: 37.1773, lon: -3.5986 },
  { name: 'Alicante', lat: 38.3452, lon: -0.4810 },
  { name: 'La Coruña', lat: 43.3623, lon: -8.4115 },
  { name: 'Santiago de Compostela', lat: 42.8782, lon: -8.5448 },
  { name: 'Palma de Mallorca', lat: 39.5696, lon: 2.6502 },
];

// --- Helpers de Estilo ---
const getOccupancyColor = (occupancy) => {
  if (occupancy === undefined || occupancy === null) return '#3b82f6';
  if (occupancy < 50) return '#10b981';
  if (occupancy < 80) return '#f59e0b';
  return '#ef4444';
};

const getOccupancyLabel = (occupancy) => {
  if (occupancy === undefined || occupancy === null) return 'Sin datos';
  if (occupancy < 50) return 'Baja';
  if (occupancy < 80) return 'Media';
  return 'Alta';
};

// --- Helpers de Fechas para Eventos ---
const formatEventDateRange = (startIso, endIso) => {
  if (!startIso || !endIso) return 'Fecha por confirmar';
  try {
    const start = new Date(startIso);
    const end = new Date(endIso);
    
    const startDate = start.toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' });
    const startTime = start.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
    const endDate = end.toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' });
    const endTime = end.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
    
    // Same day: "14 jun · 21:00 – 01:00"
    if (startDate === endDate) {
      return `${startDate} · ${startTime} – ${endTime}`;
    }
    // Different days: "14 jun 21:00 → 16 jun 13:00"
    return `${startDate} ${startTime} → ${endDate} ${endTime}`;
  } catch {
    return 'Fecha no disponible';
  }
};

const getProximityBadge = (startIso) => {
  if (!startIso) return null;
  try {
    const eventDate = new Date(startIso);
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    
    const tomorrow = new Date(today);
    tomorrow.setDate(tomorrow.getDate() + 1);
    
    const weekLater = new Date(today);
    weekLater.setDate(weekLater.getDate() + 7);
    
    const eventDay = new Date(eventDate);
    eventDay.setHours(0, 0, 0, 0);
    
    if (eventDay.getTime() === today.getTime()) {
      return { label: 'HOY', color: 'bg-red-500', textColor: 'text-white' };
    }
    if (eventDay.getTime() === tomorrow.getTime()) {
      return { label: 'MAÑANA', color: 'bg-orange-500', textColor: 'text-white' };
    }
    if (eventDay.getTime() < weekLater.getTime()) {
      return { label: 'Esta semana', color: 'bg-yellow-500', textColor: 'text-white' };
    }
    return null;
  } catch {
    return null;
  }
};

const createPOIIcon = (occupancy) => {
  const color = getOccupancyColor(occupancy);
  const iconHtml = renderToString(<MapPin color={color} fill={color} size={30} />);
  return L.divIcon({
    html: `<div style="transform: translate(-50%, -100%); width:30px; height:30px; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.3));">${iconHtml}</div>`,
    className: 'bg-transparent border-0',
    iconSize: [0, 0],
    iconAnchor: [0, 0],
  });
};

const createEventIcon = () => {
  const iconHtml = renderToString(<Calendar color="#7c3aed" fill="#7c3aed" size={28} />);
  return L.divIcon({
    html: `<div style="transform: translate(-50%, -100%); width:28px; height:28px; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.3));">${iconHtml}</div>`,
    className: 'bg-transparent border-0',
    iconSize: [0, 0],
    iconAnchor: [0, 0],
  });
};

const createClusterIcon = (cluster) => {
  const children = cluster.getAllChildMarkers();
  const count = children.length;
  let totalOcc = 0, withOcc = 0;
  children.forEach((m) => {
    const occ = m.options?.occupancy;
    if (occ !== undefined && occ !== null) { totalOcc += occ; withOcc++; }
  });
  const avgOcc = withOcc > 0 ? totalOcc / withOcc : null;
  const color = getOccupancyColor(avgOcc);
  const size = count < 10 ? 36 : count < 50 ? 44 : count < 200 ? 52 : 60;

  return L.divIcon({
    html: `<div style="width:${size}px; height:${size}px; background:${color}; border:3px solid white; border-radius:50%; display:flex; align-items:center; justify-content:center; color:white; font-weight:700; font-size:${count < 100 ? 13 : 11}px; box-shadow:0 3px 12px rgba(0,0,0,0.35); font-family:'Inter', system-ui, sans-serif;">${count}</div>`,
    className: 'bg-transparent border-0',
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
};

// --- Sub-componentes ---
const CityFocusController = ({ selectedCity }) => {
  const map = useMap();
  useEffect(() => {
    if (!selectedCity) {
      map.setView(DEFAULT_CENTER, DEFAULT_ZOOM, { animate: true });
      return;
    }
    const city = CITY_FOCUS.find((item) => item.name === selectedCity);
    if (city) {
      const padding = 0.008;
      map.fitBounds([[city.lat - padding, city.lon - padding], [city.lat + padding, city.lon + padding]], { animate: true, duration: 1.2, maxZoom: 17, padding: [24, 24] });
    }
  }, [map, selectedCity]);
  return null;
};

const EventFocusController = ({ eventFocus }) => {
  const map = useMap();

  useEffect(() => {
    const coordinates = eventFocus?.coordinates;
    if (!Array.isArray(coordinates) || coordinates.length < 2) {
      return;
    }

    const [lat, lng] = coordinates;
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) {
      return;
    }

    map.flyTo([lat, lng], eventFocus.zoom || 16, { animate: true, duration: 1.2 });
  }, [eventFocus, map]);

  return null;
};

const OccupancyBadge = ({ occupancy }) => (
  <span style={{ backgroundColor: getOccupancyColor(occupancy) }} className="px-2 py-0.5 rounded text-xs font-bold text-white">
    {getOccupancyLabel(occupancy)} {occupancy != null ? `(${occupancy}%)` : ''}
  </span>
);

const StatsBar = ({ pois, events, showPois, showEvents, setShowPois, setShowEvents }) => (
  <div className="absolute top-4 left-1/2 -translate-x-1/2 z-[1000] flex gap-2">
    <div className="bg-white/90 backdrop-blur-sm rounded-full px-4 py-1.5 shadow-lg border border-slate-200 flex items-center gap-3 text-sm font-medium text-slate-700">
      <button 
        onClick={() => setShowPois(!showPois)}
        className={`flex items-center gap-1.5 px-2 py-1 rounded-md transition-all hover:bg-slate-100 ${!showPois ? 'opacity-40 grayscale' : ''}`}
      >
        <span className="w-2 h-2 rounded-full bg-emerald-500 inline-block"></span>
        {pois.length} POIs
      </button>
      <span className="w-px h-4 bg-slate-300"></span>
      <button 
        onClick={() => setShowEvents(!showEvents)}
        className={`flex items-center gap-1.5 px-2 py-1 rounded-md transition-all hover:bg-slate-100 ${!showEvents ? 'opacity-40 grayscale' : ''}`}
      >
        <span className="w-2 h-2 rounded-full bg-purple-500 inline-block"></span>
        {events.length} Eventos
      </button>
      <span className="w-px h-4 bg-slate-300"></span>
      <span className="text-slate-400 px-2">Total: {pois.length + events.length}</span>
    </div>
  </div>
);

const MapLegend = () => (
  <div className="absolute bottom-8 left-4 z-[1000] bg-white/90 backdrop-blur-sm rounded-xl shadow-lg border border-slate-200 p-3">
    <p className="text-xs font-bold text-slate-500 uppercase tracking-wide mb-2">Aforo</p>
    <div className="flex flex-col gap-1.5">
      {[{ color: '#10b981', label: 'Bajo (< 50%)' }, { color: '#f59e0b', label: 'Medio (< 80%)' }, { color: '#ef4444', label: 'Alto (≥ 80%)' }, { color: '#3b82f6', label: 'Sin datos' }].map(({ color, label }) => (
        <div key={label} className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full flex-shrink-0" style={{ background: color }}></span>
          <span className="text-xs text-slate-600">{label}</span>
        </div>
      ))}
      <div className="border-t border-slate-200 mt-1 pt-1.5 flex items-center gap-2">
        <Calendar size={12} color="#7c3aed" /><span className="text-xs text-slate-600">Evento</span>
      </div>
    </div>
  </div>
);

const MapFocusBar = ({ selectedCity, setSelectedCity }) => (
  <div className="absolute top-4 right-4 z-[1000] bg-white/90 backdrop-blur-sm rounded-xl shadow-lg border border-slate-200 p-3 w-[240px]">
    <div className="flex items-center gap-2 mb-2">
      <Layers size={14} className="text-slate-500" />
      <p className="text-xs font-bold text-slate-500 uppercase tracking-wide">Enfoque geográfico</p>
    </div>
    <label className="block text-xs text-slate-500 mb-1" htmlFor="city-focus-select">
      Ciudad
    </label>
    <select
      id="city-focus-select"
      value={selectedCity}
      onChange={(e) => setSelectedCity(e.target.value)}
      className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 shadow-sm focus:border-blue-500 focus:outline-none"
    >
      <option value="">Vista nacional</option>
      {CITY_FOCUS.map((city) => <option key={city.name} value={city.name}>{city.name}</option>)}
    </select>
    <p className="mt-2 text-[11px] text-slate-500 leading-snug">
      El mapa hace zoom profundo para verificar footprints reales cuando eliges una ciudad.
    </p>
  </div>
);

// --- Componente Principal ---
export default function MapView() {
  const location = useLocation();
  const [pois, setPois] = useState([]);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCity, setSelectedCity] = useState('');
  const [selectedPoi, setSelectedPoi] = useState(null);
  
  // Estado para los filtros visuales
  const [showPois, setShowPois] = useState(true);
  const [showEvents, setShowEvents] = useState(true);
  const eventFocus = location.state?.eventFocus || null;

  const fetchData = useCallback(async () => {
    try {
      const [poisRes, eventsRes] = await Promise.all([fetch(`${API_BASE}/pois`), fetch(`${API_BASE}/events`)]);
      if (poisRes.ok) { const data = await poisRes.json(); setPois(data.pois || []); }
      if (eventsRes.ok) { const data = await eventsRes.json(); setEvents(data.events || []); }
    } catch (error) { console.error('Error fetching data:', error); } finally { setLoading(false); }
  }, []);

  useEffect(() => { 
    fetchData(); 
    const interval = setInterval(fetchData, 300000); 
    return () => clearInterval(interval); 
  }, [fetchData]);

  const openPoiDetails = (poi) => {
    const loc = poi.location?.value;
    if (!loc || loc.type !== 'Point') return;
    setSelectedPoi({
      id: poi.id,
      name: poi.name?.value || poi.id,
      type: poi.type || 'POI',
      occupancy: poi.occupancy?.value,
      description: poi.description?.value || '',
      city: poi.city?.value || '',
      address: poi.address?.value || '',
    });
  };

  const renderPOIMarker = (poi) => {
    const loc = poi.location?.value;
    if (!loc || loc.type !== 'Point') return null;
    const [lng, lat] = loc.coordinates;
    const occupancy = poi.occupancy?.value;
    const name = poi.name?.value || poi.id;
    const description = poi.description?.value || '';
    const city = poi.city?.value || '';
    const address = poi.address?.value || '';

    return (
      <Marker
        key={poi.id}
        position={[lat, lng]}
        icon={createPOIIcon(occupancy)}
        occupancy={occupancy}
        eventHandlers={{ click: () => openPoiDetails(poi) }}
      >
        <Popup className="rounded-xl overflow-hidden shadow-xl border-0" maxWidth={250}>
          <div className="p-1 min-w-[220px]">
            <div className="flex items-start justify-between gap-2 border-b pb-2 mb-2">
              <div><h3 className="font-bold text-slate-800 leading-tight text-sm">{name}</h3>{city && <p className="text-xs text-slate-400 mt-0.5">{city}</p>}</div>
              <span className="text-xs bg-slate-100 text-slate-500 px-1.5 py-0.5 rounded font-medium whitespace-nowrap">{poi.type}</span>
            </div>
            {description && <p className="text-xs text-slate-500 mb-2">{description}</p>}
            {address && (
              <div className="mb-2 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Dirección verificada</p>
                <p className="text-xs text-slate-600 leading-snug">{address}</p>
              </div>
            )}
            <div className="flex justify-between items-center bg-slate-50 px-2 py-1.5 rounded-lg border">
              <span className="text-xs font-medium text-slate-500 uppercase tracking-wide">Ocupación</span>
              <OccupancyBadge occupancy={occupancy} />
            </div>
            <button
              type="button"
              onClick={() => openPoiDetails(poi)}
              className="mt-2 w-full rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-slate-800"
            >
              Ver tendencia
            </button>
          </div>
        </Popup>
      </Marker>
    );
  };

  const renderEventMarker = (event) => {
    const loc = event.location?.value;
    if (!loc || loc.type !== 'Point') return null;
    const [lng, lat] = loc.coordinates;
    const name = event.name?.value || event.id;
    const description = event.description?.value || '';
    const city = event.city?.value || '';
    const address = event.address?.value || '';
    const startDate = event.startDate?.value;
    const endDate = event.endDate?.value;
    const linkedPoi = pois.find((poi) => poi.id === event.atLocation?.value);
    const proximityBadge = getProximityBadge(startDate);

    return (
      <Marker key={event.id} position={[lat, lng]} icon={createEventIcon()}>
        <Popup className="rounded-xl overflow-hidden shadow-xl border-0" maxWidth={250}>
          <div className="p-1 min-w-[220px]">
            <div className="flex items-start justify-between gap-2 border-b pb-2 mb-2">
              <div><h3 className="font-bold text-slate-800 leading-tight text-sm">{name}</h3>{city && <p className="text-xs text-slate-400 mt-0.5">{city}</p>}</div>
              <span className="text-xs bg-purple-100 text-purple-600 px-1.5 py-0.5 rounded font-medium">Evento</span>
            </div>
            {description && <p className="text-xs text-slate-500 mb-2">{description}</p>}
            {(startDate || endDate) && (
              <div className="mt-2 rounded-lg border border-amber-100 bg-amber-50 px-2 py-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-amber-600 mb-1">Fecha y hora</p>
                    <p className="text-xs text-amber-900 leading-snug">{formatEventDateRange(startDate, endDate)}</p>
                  </div>
                  {proximityBadge && (
                    <span className={`${proximityBadge.color} ${proximityBadge.textColor} px-2 py-1 rounded text-[10px] font-bold whitespace-nowrap mt-0.5`}>
                      {proximityBadge.label}
                    </span>
                  )}
                </div>
              </div>
            )}
            {linkedPoi && (
              <div className="mt-2 rounded-lg border border-purple-100 bg-purple-50 px-2 py-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-purple-500">Ubicado en</p>
                <p className="text-xs text-purple-700 leading-snug">{linkedPoi.name?.value || linkedPoi.id}</p>
              </div>
            )}
            {address && (
              <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Dirección verificada</p>
                <p className="text-xs text-slate-600 leading-snug">{address}</p>
              </div>
            )}
          </div>
        </Popup>
      </Marker>
    );
  };

  return (
    <div className="flex-1 relative flex flex-col">
      {loading && pois.length === 0 && events.length === 0 && (
        <div className="absolute inset-0 z-[2000] flex items-center justify-center bg-white/60 backdrop-blur-sm">
          <div className="flex flex-col items-center gap-3">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
            <p className="text-slate-600 text-sm font-medium">Cargando mapa nacional...</p>
          </div>
        </div>
      )}

      <div className="flex-1 w-full relative z-0">
        <MapContainer center={DEFAULT_CENTER} zoom={DEFAULT_ZOOM} className="w-full h-full absolute inset-0" zoomControl={true}>
          <CityFocusController selectedCity={selectedCity} />
          <EventFocusController eventFocus={eventFocus} />
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
            url="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
          />

          {/* POIs Cluster - Siempre montado, vaciamos su interior si se oculta */}
          {pois.length > 0 && (
            <MarkerClusterGroup 
              key="cluster-pois"
              chunkedLoading 
              maxClusterRadius={60} 
              iconCreateFunction={createClusterIcon} 
              showCoverageOnHover={false} 
              zoomToBoundsOnClick={true} 
              spiderfyOnMaxZoom={true} 
              disableClusteringAtZoom={16}
            >
              {showPois ? pois.map(renderPOIMarker) : null}
            </MarkerClusterGroup>
          )}

          {/* Events Cluster - Siempre montado, vaciamos su interior si se oculta */}
          {events.length > 0 && (
            <MarkerClusterGroup 
              key="cluster-events"
              chunkedLoading 
              maxClusterRadius={50} 
              showCoverageOnHover={false} 
              zoomToBoundsOnClick={true} 
              spiderfyOnMaxZoom={true} 
              disableClusteringAtZoom={16}
            >
              {showEvents ? events.map(renderEventMarker) : null}
            </MarkerClusterGroup>
          )}
        </MapContainer>

        <MapFocusBar selectedCity={selectedCity} setSelectedCity={setSelectedCity} />
        <StatsBar pois={pois} events={events} showPois={showPois} showEvents={showEvents} setShowPois={setShowPois} setShowEvents={setShowEvents} />
        <MapLegend />

        {selectedPoi && (
          <div className="fixed inset-0 z-[2500] flex items-center justify-center bg-slate-950/50 px-4 py-6 backdrop-blur-sm">
            <div className="relative w-full max-w-5xl overflow-hidden rounded-3xl border border-white/10 bg-white shadow-2xl">
              <div className="flex items-start justify-between gap-4 border-b border-slate-200 bg-gradient-to-r from-slate-900 via-slate-800 to-slate-900 px-6 py-5 text-white">
                <div>
                  <div className="flex items-center gap-2 text-sky-300">
                    <TrendingUp className="h-4 w-4" />
                    <span className="text-xs font-semibold uppercase tracking-[0.22em]">Vista de detalles</span>
                  </div>
                  <h3 className="mt-2 text-2xl font-bold leading-tight">{selectedPoi.name}</h3>
                  <p className="mt-1 text-sm text-slate-300">{selectedPoi.city || selectedPoi.type}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedPoi(null)}
                  className="rounded-full p-2 text-slate-300 transition-colors hover:bg-white/10 hover:text-white"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="grid gap-6 p-6 lg:grid-cols-[320px_minmax(0,1fr)]">
                <div className="space-y-4">
                  <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Tipo</p>
                    <p className="mt-1 text-sm font-semibold text-slate-900">{selectedPoi.type}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Aforo actual</p>
                    <div className="mt-2 flex items-center gap-3">
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
                        <div
                          className="h-full rounded-full transition-all"
                          style={{ width: `${selectedPoi.occupancy ?? 0}%`, background: 'linear-gradient(90deg, #3b82f6, #a855f7)' }}
                        />
                      </div>
                      <span className="text-sm font-bold text-slate-900">{selectedPoi.occupancy ?? 'Sin datos'}%</span>
                    </div>
                  </div>
                  {selectedPoi.description && (
                    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Descripción</p>
                      <p className="mt-2 text-sm leading-relaxed text-slate-600">{selectedPoi.description}</p>
                    </div>
                  )}
                  {selectedPoi.address && (
                    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Dirección verificada</p>
                      <p className="mt-2 text-sm leading-relaxed text-slate-600">{selectedPoi.address}</p>
                    </div>
                  )}
                </div>

                <div className="rounded-3xl border border-slate-200 bg-gradient-to-br from-slate-50 via-white to-slate-50 p-5 shadow-inner">
                  <div className="mb-4 flex items-center justify-between gap-3">
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Tendencia predictiva</p>
                      <p className="text-sm text-slate-500">Histórico de 12 horas + predicción de las próximas 4 horas</p>
                    </div>
                  </div>
                  <OccupancyChart poiId={selectedPoi.id} />
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}