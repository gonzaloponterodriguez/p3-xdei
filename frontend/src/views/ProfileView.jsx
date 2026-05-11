import { useState, useEffect } from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  Filler,
  Title,
  Tooltip,
  Legend,
  ArcElement,
} from 'chart.js';
import { Bar, Doughnut, Line } from 'react-chartjs-2';
import { UserCircle, Wallet, Clock, MapPin, Activity } from 'lucide-react';

// Register ChartJS components
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  Filler,
  ArcElement,
  Title,
  Tooltip,
  Legend
);

const API_BASE = 'http://localhost:8000';

// Simulated Data
const spendingData = {
  labels: ['Restaurantes', 'Museos', 'Transporte', 'Souvenirs', 'Otros'],
  datasets: [
    {
      label: 'Gasto Medio (€)',
      data: [120, 45, 30, 60, 25],
      backgroundColor: 'rgba(59, 130, 246, 0.8)',
      borderColor: 'rgba(59, 130, 246, 1)',
      borderWidth: 1,
      borderRadius: 6,
    },
  ],
};

const spendingOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    title: { display: false },
  },
  scales: {
    y: {
      beginAtZero: true,
      grid: { display: true, color: '#f1f5f9' },
      border: { display: false }
    },
    x: {
      grid: { display: false },
      border: { display: false }
    }
  }
};

const visitTimeData = {
  labels: ['Museos', 'Playas', 'Monumentos', 'Parques'],
  datasets: [
    {
      data: [35, 25, 20, 20],
      backgroundColor: [
        'rgba(99, 102, 241, 0.8)', // indigo
        'rgba(16, 185, 129, 0.8)', // emerald
        'rgba(245, 158, 11, 0.8)', // amber
        'rgba(236, 72, 153, 0.8)', // pink
      ],
      borderWidth: 0,
      hoverOffset: 4,
    },
  ],
};

const visitTimeOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { position: 'right' },
  },
  cutout: '65%',
};

function OccupancyHistoryChart() {
  const [pois, setPois] = useState([]);
  const [selectedPoiId, setSelectedPoiId] = useState('');
  const [historyData, setHistoryData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [noData, setNoData] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/pois`)
      .then((r) => r.json())
      .then((data) => {
        const list = (data.pois || []).filter(
          (p) => p.type === 'Museum' || p.type === 'Beach' || p.type === 'PointOfInterest'
        );
        setPois(list);
        if (list.length > 0) setSelectedPoiId(list[0].id);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedPoiId) return;
    setLoading(true);
    setNoData(false);
    fetch(`${API_BASE}/occupancy/history/${encodeURIComponent(selectedPoiId)}?last_n=48`)
      .then((r) => r.json())
      .then((data) => {
        if (!data.index || data.index.length === 0) {
          setHistoryData(null);
          setNoData(true);
        } else {
          setHistoryData({
            labels: data.index.map((ts) =>
              new Date(ts).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
            ),
            datasets: [
              {
                label: 'Ocupación (%)',
                data: data.values,
                borderColor: 'rgba(99, 102, 241, 1)',
                backgroundColor: 'rgba(99, 102, 241, 0.08)',
                fill: true,
                tension: 0.4,
                pointRadius: 3,
                pointHoverRadius: 5,
              },
            ],
          });
          setNoData(false);
        }
        setLoading(false);
      })
      .catch(() => {
        setLoading(false);
        setNoData(true);
      });
  }, [selectedPoiId]);

  const lineOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
      y: {
        beginAtZero: true,
        max: 100,
        grid: { color: '#f1f5f9' },
        border: { display: false },
        ticks: { callback: (v) => `${v}%` },
      },
      x: {
        grid: { display: false },
        border: { display: false },
        ticks: { maxTicksLimit: 8 },
      },
    },
  };

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className="bg-indigo-50 p-2 rounded-lg text-indigo-600">
            <Activity className="w-5 h-5" />
          </div>
          <h2 className="text-lg font-bold text-slate-800">Histórico de Aforo</h2>
        </div>
        <select
          value={selectedPoiId}
          onChange={(e) => setSelectedPoiId(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-700 shadow-sm focus:border-indigo-500 focus:outline-none max-w-[220px] truncate"
        >
          {pois.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name?.value || p.id}
            </option>
          ))}
        </select>
      </div>
      <div className="h-[260px] w-full flex items-center justify-center">
        {loading && <p className="text-slate-400 text-sm">Cargando histórico...</p>}
        {!loading && noData && (
          <div className="text-center">
            <p className="text-slate-400 text-sm">Sin datos históricos aún.</p>
            <p className="text-slate-300 text-xs mt-1">
              Los datos aparecerán tras las primeras actualizaciones del simulador IoT (ciclo: 5 min).
            </p>
          </div>
        )}
        {!loading && historyData && <Line options={lineOptions} data={historyData} />}
      </div>
    </div>
  );
}

export default function ProfileView() {
  return (
    <div className="flex-1 overflow-y-auto bg-slate-50 p-4 sm:p-8">
      <div className="max-w-6xl mx-auto space-y-8">
        
        {/* Header Profile Card */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex items-center space-x-6">
          <div className="bg-blue-100 p-4 rounded-full text-blue-600">
            <UserCircle size={64} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">Brais Mendez</h1>
            <p className="text-slate-500">Turista Premium • Miembro desde 2026</p>
            <div className="flex space-x-4 mt-3">
              <span className="flex items-center text-sm font-medium text-emerald-600 bg-emerald-50 px-3 py-1 rounded-full">
                <Wallet className="w-4 h-4 mr-1" /> 280€ gastados
              </span>
              <span className="flex items-center text-sm font-medium text-indigo-600 bg-indigo-50 px-3 py-1 rounded-full">
                <MapPin className="w-4 h-4 mr-1" /> 12 POIs visitados
              </span>
            </div>
          </div>
        </div>

        {/* Charts Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          
          {/* Spending Chart */}
          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
            <div className="flex items-center space-x-3 mb-6">
              <div className="bg-blue-50 p-2 rounded-lg text-blue-600">
                <Wallet className="w-5 h-5" />
              </div>
              <h2 className="text-lg font-bold text-slate-800">Gasto por Categoría</h2>
            </div>
            <div className="h-[300px] w-full">
              <Bar options={spendingOptions} data={spendingData} />
            </div>
          </div>

          {/* Time Chart */}
          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
            <div className="flex items-center space-x-3 mb-6">
              <div className="bg-indigo-50 p-2 rounded-lg text-indigo-600">
                <Clock className="w-5 h-5" />
              </div>
              <h2 className="text-lg font-bold text-slate-800">Distribución de Tiempo</h2>
            </div>
            <div className="h-[300px] w-full relative flex justify-center items-center">
              <Doughnut options={visitTimeOptions} data={visitTimeData} />
              {/* Inner Text for Doughnut */}
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                <span className="text-3xl font-bold text-slate-800">14h</span>
                <span className="text-xs font-medium text-slate-500 uppercase">Total</span>
              </div>
            </div>
          </div>

        </div>

        {/* Occupancy History — full width */}
        <OccupancyHistoryChart />

      </div>
    </div>
  );
}
