/* eslint-disable react/prop-types */
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { GraduationCap, MapPin, HeartHandshake, MessageCircle, Sparkles, ShieldCheck, Calendar, Ticket, ArrowRight } from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const DEFAULT_USER_ID = 'urn:ngsi-ld:TouristProfile:SICUE00001';

const TAB_OPTIONS = [
  { id: 'recomendados', label: 'Recomendados' },
  { id: 'detalle', label: 'Panel de afinidad' },
];

const initialsFromName = (name = 'S') =>
  name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('') || 'S';

const formatLabel = (value) =>
  String(value || '')
    .replace(/[_-]/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase());

const getEventCoordinates = (event) => {
  const coordinates = event.location?.value?.coordinates || event.poi?.location?.value?.coordinates;
  if (!Array.isArray(coordinates) || coordinates.length < 2) {
    return null;
  }

  const [lng, lat] = coordinates;
  if (Number.isFinite(lat) && Number.isFinite(lng)) {
    return [lat, lng];
  }

  return null;
};

function MatchCard({ match }) {
  const score = Math.max(0, Math.min(100, Math.round((match.affinity || 0) * 100)));
  const avatar = initialsFromName(match.name);

  return (
    <article className="group rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition-all hover:-translate-y-1 hover:shadow-xl hover:shadow-blue-100/70">
      <div className="flex items-start gap-4">
        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 via-cyan-500 to-emerald-400 text-lg font-bold text-white shadow-lg shadow-blue-200">
          {avatar}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="truncate text-lg font-semibold text-slate-900">{match.name}</h3>
              <p className="mt-1 text-sm text-slate-500">Estudiante SICUE en {match.hostCity}</p>
            </div>

            <div className={`rounded-full px-3 py-1 text-right text-xs font-semibold
              ${score > 65 ? 'bg-gradient-to-br from-purple-600 to-emerald-500 text-white' : score >= 40 ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-700'}`}>
              {score > 65 ? 'Alta afinidad 🔥' : score >= 40 ? 'Afinidad Media' : 'Explora algo nuevo'} · {score}%
            </div>
          </div>

          <div className="mt-4 space-y-2 text-sm text-slate-600">
            <div className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-blue-600" />
              <span>{match.degree}</span>
            </div>
            <div className="flex items-center gap-2">
              <MapPin className="h-4 w-4 text-rose-500" />
              <span>{match.homeCity}</span>
            </div>
          </div>

          <div className="mt-4">
            <div className="mb-2 flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Nivel de afinidad</span>
              <span>{score}/100</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-gradient-to-r from-blue-600 via-cyan-500 to-emerald-500 transition-all"
                style={{ width: `${score}%` }}
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {match.interests?.length ? (
              match.interests.map((interest) => (
                <span
                  key={`${match.user_id}-${interest}`}
                  className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700"
                >
                  {formatLabel(interest)}
                </span>
              ))
            ) : (
              <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-500">
                Sin intereses declarados
              </span>
            )}
          </div>

          <div className="mt-5 flex gap-3">
            <button
              type="button"
              onClick={() => window.alert(`Solicitud enviada a ${match.name}`)}
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-2xl bg-slate-900 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-slate-800"
            >
              <MessageCircle className="h-4 w-4" />
              Conectar
            </button>
            <button
              type="button"
              onClick={() => window.alert(`Solicitud enviada a ${match.name}`)}
              className="inline-flex items-center justify-center rounded-2xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm font-semibold text-blue-700 transition-colors hover:bg-blue-100"
            >
              <HeartHandshake className="h-4 w-4" />
              Saludar
            </button>
          </div>
        </div>
      </div>
    </article>
  );
}

function EventCard({ event, onViewMap }) {
  const score = Math.max(0, Math.min(100, Math.round(event.match_score || 0)));
  const poiName = event.poi?.name || event.poi?.id || event.atLocation || 'Ubicación no disponible';
  const accentClass = score > 65
    ? 'border-transparent bg-gradient-to-br from-purple-600 via-fuchsia-600 to-emerald-500 text-white shadow-lg'
    : score >= 40
    ? 'border-yellow-100 bg-yellow-50 shadow-sm'
    : 'border-slate-200 bg-white shadow-sm';

  return (
    <article className={`group min-w-[320px] max-w-[360px] snap-start rounded-3xl border p-5 transition-all hover:-translate-y-1 hover:shadow-xl ${accentClass}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-slate-950 via-blue-900 to-cyan-600 text-white shadow-lg shadow-slate-200">
          <Calendar className="h-5 w-5" />
        </div>

        <div className={`rounded-full px-3 py-1 text-xs font-semibold ${score > 65 ? 'bg-gradient-to-r from-purple-700 to-emerald-500 text-white' : score >= 40 ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600'}`}>
          {score > 65 ? '🔥 Alta afinidad' : score >= 40 ? '⚡ Afinidad media' : '🔎 Explora'} · {score}%
        </div>
      </div>

      <div className="mt-4 space-y-3">
        <div>
          <h3 className="text-lg font-bold leading-tight text-slate-900">{event.name}</h3>
          <p className="mt-2 line-clamp-2 text-sm leading-6 text-slate-600">{event.description || 'Evento recomendado según tus intereses.'}</p>
        </div>

        <div className="rounded-2xl bg-slate-50 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">Ubicación</p>
          <p className="mt-1 text-sm font-medium text-slate-800">{poiName}</p>
          {event.address ? <p className="mt-1 text-xs text-slate-500">{event.address}</p> : null}
        </div>

        {event.poi?.category?.length ? (
          <div className="flex flex-wrap gap-2">
            {event.poi.category.slice(0, 3).map((category) => (
              <span key={`${event.id}-${category}`} className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
                {formatLabel(category)}
              </span>
            ))}
          </div>
        ) : null}

        <button
          type="button"
          onClick={onViewMap}
          className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-950 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-slate-800"
        >
          <Ticket className="h-4 w-4" />
          Ver en el mapa
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    </article>
  );
}

export default function CommunityView() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('recomendados');
  const [matches, setMatches] = useState([]);
  const [recommendedEvents, setRecommendedEvents] = useState([]);
  const [hostCity, setHostCity] = useState('');
  const [loading, setLoading] = useState(true);
  const [eventsLoading, setEventsLoading] = useState(true);
  const [error, setError] = useState('');
  const [eventsError, setEventsError] = useState('');

  useEffect(() => {
    let alive = true;

    const loadMatches = async () => {
      try {
        setLoading(true);
        setError('');

        const response = await fetch(`${API_BASE}/match/${DEFAULT_USER_ID}?limit=12`);
        if (!response.ok) {
          throw new Error(`Backend respondió ${response.status}`);
        }

        const data = await response.json();
        if (!alive) return;

        setMatches(data.matches || []);
        setHostCity(data.hostCity || '');
      } catch (err) {
        if (!alive) return;
        setError(err.message || 'No se pudieron cargar las recomendaciones');
      } finally {
        if (alive) setLoading(false);
      }
    };

    const loadEvents = async () => {
      try {
        setEventsLoading(true);
        setEventsError('');

        const response = await fetch(`${API_BASE}/recommend_events/${DEFAULT_USER_ID}?limit=8`);
        if (!response.ok) {
          throw new Error(`Backend respondió ${response.status}`);
        }

        const data = await response.json();
        if (!alive) return;

        setRecommendedEvents(data.events || []);
      } catch (err) {
        if (!alive) return;
        setEventsError(err.message || 'No se pudieron cargar los eventos recomendados');
      } finally {
        if (alive) setEventsLoading(false);
      }
    };

    loadMatches();
    loadEvents();

    return () => {
      alive = false;
    };
  }, []);

  const summary = useMemo(() => {
    if (!matches.length) {
      return {
        avgScore: 0,
        topDegree: 'N/D',
        sharedInterestCount: 0,
      };
    }

    const avgScore = Math.round(
      matches.reduce((acc, match) => acc + (match.affinity || 0), 0) * 100 / matches.length
    );

    const degreeMap = matches.reduce((acc, match) => {
      acc[match.degree] = (acc[match.degree] || 0) + 1;
      return acc;
    }, {});

    const topDegree = Object.entries(degreeMap).sort((a, b) => b[1] - a[1])[0]?.[0] || 'N/D';
    const sharedInterestCount = new Set(matches.flatMap((match) => match.shared_interests || [])).size;

    return { avgScore, topDegree, sharedInterestCount };
  }, [matches]);

  const visibleMatches = activeTab === 'recomendados' ? matches.slice(0, 6) : matches;

  const handleViewEventOnMap = (event) => {
    const coordinates = getEventCoordinates(event);
    if (!coordinates) {
      window.alert('No se pudieron localizar las coordenadas de este evento');
      return;
    }

    navigate('/', {
      state: {
        eventFocus: {
          id: event.id,
          name: event.name,
          coordinates,
          zoom: 16,
          city: event.city,
          address: event.address,
          poiName: event.poi?.name,
        },
      },
    });
  };

  return (
    <div className="flex-1 overflow-y-auto bg-slate-50 px-4 py-6 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <section className="overflow-hidden rounded-[2rem] bg-gradient-to-br from-slate-950 via-blue-950 to-cyan-900 p-6 text-white shadow-2xl shadow-slate-900/20 sm:p-8">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-2xl space-y-4">
              <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-4 py-2 text-sm font-medium text-cyan-100 backdrop-blur">
                <Sparkles className="h-4 w-4" />
                Comunidad SICUE
              </div>
              <div>
                <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Encuentra estudiantes afines en tu ciudad de destino</h1>
                <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-200 sm:text-base">
                  Recomendaciones sociales calculadas por el backend con similitud de intereses, ciudad de origen y carrera.
                </p>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3 lg:min-w-[420px]">
              <div className="rounded-2xl border border-white/10 bg-white/10 p-4 backdrop-blur">
                <p className="text-xs uppercase tracking-[0.2em] text-cyan-100/80">Ciudad destino</p>
                <p className="mt-2 text-lg font-semibold">{hostCity || 'Cargando...'}</p>
              </div>
              <div className="rounded-2xl border border-white/10 bg-white/10 p-4 backdrop-blur">
                <p className="text-xs uppercase tracking-[0.2em] text-cyan-100/80">Afinidad media</p>
                <p className="mt-2 text-lg font-semibold">{summary.avgScore}%</p>
              </div>
              <div className="rounded-2xl border border-white/10 bg-white/10 p-4 backdrop-blur">
                <p className="text-xs uppercase tracking-[0.2em] text-cyan-100/80">Carrera más frecuente</p>
                <p className="mt-2 text-lg font-semibold">{summary.topDegree}</p>
              </div>
            </div>
          </div>
        </section>

        <section className="overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between gap-4 border-b border-slate-100 px-5 py-4 sm:px-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.22em] text-cyan-600">Descubre planes</p>
              <h2 className="mt-1 text-2xl font-bold text-slate-950">Eventos Recomendados para Ti</h2>
            </div>
            <div className="hidden items-center gap-2 rounded-full bg-slate-100 px-3 py-2 text-sm font-medium text-slate-600 md:flex">
              <Sparkles className="h-4 w-4 text-cyan-600" />
              Afinidad calculada por intereses y ciudad
            </div>
          </div>

          <div className="px-5 py-5 sm:px-6">
            {eventsLoading ? (
              <div className="flex gap-4 overflow-x-auto pb-2">
                {Array.from({ length: 4 }).map((_, index) => (
                  <div key={index} className="h-72 min-w-[320px] animate-pulse rounded-3xl border border-slate-200 bg-slate-100/70" />
                ))}
              </div>
            ) : eventsError ? (
              <div className="rounded-3xl border border-rose-200 bg-rose-50 p-6 text-rose-700">
                <div className="flex items-center gap-2 font-semibold">
                  <ShieldCheck className="h-5 w-5" />
                  No se pudieron cargar los eventos recomendados
                </div>
                <p className="mt-2 text-sm">{eventsError}</p>
              </div>
            ) : recommendedEvents.length ? (
              <div className="flex snap-x snap-mandatory gap-4 overflow-x-auto pb-2">
                {recommendedEvents.map((event) => (
                  <EventCard key={event.id} event={event} onViewMap={() => handleViewEventOnMap(event)} />
                ))}
              </div>
            ) : (
              <div className="rounded-3xl border border-slate-200 bg-slate-50 p-8 text-center text-slate-500">
                No hay eventos recomendados para mostrar.
              </div>
            )}
          </div>
        </section>

        <section className="rounded-3xl border border-slate-200 bg-white p-2 shadow-sm">
          <div className="flex flex-wrap gap-2 border-b border-slate-100 p-2">
            {TAB_OPTIONS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`rounded-2xl px-4 py-2 text-sm font-semibold transition-colors ${
                  activeTab === tab.id
                    ? 'bg-blue-600 text-white shadow-lg shadow-blue-200'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="p-4 sm:p-6">
            {loading ? (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {Array.from({ length: 6 }).map((_, index) => (
                  <div key={index} className="h-72 animate-pulse rounded-3xl border border-slate-200 bg-slate-100/70" />
                ))}
              </div>
            ) : error ? (
              <div className="rounded-3xl border border-rose-200 bg-rose-50 p-6 text-rose-700">
                <div className="flex items-center gap-2 font-semibold">
                  <ShieldCheck className="h-5 w-5" />
                  No se pudieron cargar las recomendaciones
                </div>
                <p className="mt-2 text-sm">{error}</p>
              </div>
            ) : visibleMatches.length ? (
              <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
                {visibleMatches.map((match) => (
                  <MatchCard key={match.user_id} match={match} />
                ))}
              </div>
            ) : (
              <div className="rounded-3xl border border-slate-200 bg-slate-50 p-8 text-center text-slate-500">
                No hay estudiantes recomendados para mostrar.
              </div>
            )}
          </div>
        </section>

        {activeTab === 'detalle' && matches.length > 0 && (
          <section className="grid gap-5 lg:grid-cols-[1.2fr_0.8fr]">
            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-bold text-slate-900">Mapa de afinidad</h2>
              <p className="mt-2 text-sm text-slate-500">Resumen visual de los factores que más peso están aportando al matching.</p>

              <div className="mt-6 space-y-4">
                {matches.slice(0, 4).map((match) => {
                  const score = Math.max(0, Math.min(100, Math.round((match.affinity || 0) * 100)));
                  return (
                    <div key={`detail-${match.user_id}`} className="space-y-2">
                      <div className="flex items-center justify-between text-sm">
                        <span className="font-medium text-slate-800">{match.name}</span>
                        <span className="text-slate-500">{score}%</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                        <div className="h-full rounded-full bg-gradient-to-r from-fuchsia-500 to-blue-500" style={{ width: `${score}%` }} />
                      </div>
                      <p className="text-xs text-slate-500">
                        {match.same_degree ? 'Comparte carrera' : 'Carrera distinta'} ·{' '}
                        {match.same_home_city ? 'Mismo origen' : 'Origen distinto'} ·{' '}
                        {match.shared_interests?.length ? `Intereses comunes: ${match.shared_interests.join(', ')}` : 'Sin intereses comunes'}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-bold text-slate-900">Indicadores rápidos</h2>
              <div className="mt-6 space-y-4">
                <div className="rounded-2xl bg-slate-50 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Perfil base</p>
                  <p className="mt-2 text-sm text-slate-700">{DEFAULT_USER_ID}</p>
                </div>
                <div className="rounded-2xl bg-slate-50 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Intereses compartidos únicos</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">{summary.sharedInterestCount}</p>
                </div>
                <div className="rounded-2xl bg-slate-50 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Modo de matching</p>
                  <p className="mt-2 text-sm text-slate-700">Similitud del coseno sobre carrera, origen, destino e intereses.</p>
                </div>
              </div>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}