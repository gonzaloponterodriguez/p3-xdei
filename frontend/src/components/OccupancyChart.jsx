/* eslint-disable react/prop-types */
import { useEffect, useMemo, useState } from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend,
} from 'chart.js';
import { Line } from 'react-chartjs-2';
import { LoaderCircle, AlertCircle } from 'lucide-react';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend);

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const formatTimeLabel = (timestamp) => {
  if (!timestamp) return '';
  try {
    return new Date(timestamp).toLocaleTimeString('es-ES', {
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return timestamp;
  }
};

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: {
    mode: 'index',
    intersect: false,
  },
  plugins: {
    legend: {
      display: true,
      position: 'top',
      labels: {
        usePointStyle: true,
        boxWidth: 10,
        boxHeight: 10,
      },
    },
    tooltip: {
      callbacks: {
        label: (context) => `${context.dataset.label}: ${Math.round(context.parsed.y)}%`,
      },
    },
  },
  scales: {
    y: {
      beginAtZero: true,
      suggestedMax: 100,
      ticks: {
          callback: (value) => `${Math.round(value)}%`,
      },
      grid: {
        color: 'rgba(148, 163, 184, 0.18)',
      },
    },
    x: {
      grid: {
        display: false,
      },
      ticks: {
        maxRotation: 0,
        autoSkip: true,
        maxTicksLimit: 8,
      },
    },
  },
};

function buildChartData(history, prediction) {
  if (!history.length || !prediction.length) {
    return null;
  }

  const labels = [
    ...history.map((point) => formatTimeLabel(point.timestamp)),
    ...prediction.slice(1).map((point) => formatTimeLabel(point.timestamp)),
  ];

  const historyValues = [
    ...history.map((point) => point.value),
    ...Array(Math.max(0, prediction.length - 1)).fill(null),
  ];

  const predictionValues = [
    ...Array(Math.max(0, history.length - 1)).fill(null),
    ...prediction.map((point) => point.value),
  ];

  return {
    labels,
    datasets: [
      {
        label: 'Histórico',
        data: historyValues.map((value) => (value === null ? null : Math.round(value))),
        borderColor: '#3b82f6',
        borderDash: [],
        borderWidth: 2.5,
        pointRadius: 2,
        pointHoverRadius: 5,
        tension: 0.4,
        fill: false,
      },
      {
        label: 'Predicción',
        data: predictionValues.map((value) => (value === null ? null : Math.round(value))),
        borderColor: '#a855f7',
        borderDash: [5, 5],
        borderWidth: 2.5,
        pointRadius: 2,
        pointHoverRadius: 5,
        tension: 0.4,
        fill: false,
      },
    ],
  };
}

export default function OccupancyChart({ poiId }) {
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!poiId) {
      setPayload(null);
      return;
    }

    const abortController = new AbortController();
    setLoading(true);
    setError('');

    fetch(`${API_BASE}/occupancy_trend/${encodeURIComponent(poiId)}`, {
      signal: abortController.signal,
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error('No se pudo cargar la tendencia de aforo.');
        }
        return response.json();
      })
      .then((data) => setPayload(data))
      .catch((fetchError) => {
        if (fetchError.name !== 'AbortError') {
          setError(fetchError.message || 'Error al cargar la tendencia.');
        }
      })
      .finally(() => setLoading(false));

    return () => abortController.abort();
  }, [poiId]);

  const chartData = useMemo(() => {
    if (!payload) {
      return null;
    }
    return buildChartData(payload.history || [], payload.prediction || []);
  }, [payload]);

  if (loading) {
    return (
      <div className="flex h-[320px] items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white">
        <div className="flex flex-col items-center gap-3 text-slate-500">
          <LoaderCircle className="h-7 w-7 animate-spin text-sky-500" />
          <p className="text-sm font-medium">Cargando tendencia...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-[320px] items-center justify-center rounded-2xl border border-rose-100 bg-rose-50 px-6 text-center text-sm text-rose-700">
        <div className="max-w-md space-y-2">
          <AlertCircle className="mx-auto h-6 w-6 text-rose-500" />
          <p className="font-semibold">No se pudo cargar la gráfica</p>
          <p className="text-rose-600/90">{error}</p>
        </div>
      </div>
    );
  }

  if (!chartData) {
    return (
      <div className="flex h-[320px] items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white text-sm text-slate-500">
        Sin datos de aforo para mostrar.
      </div>
    );
  }

  return (
    <div className="h-[320px] rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <Line data={chartData} options={chartOptions} />
    </div>
  );
}
