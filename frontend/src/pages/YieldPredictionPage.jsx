import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  Wheat,
  CloudRain,
  Thermometer,
  FlaskConical,
  Calendar,
  MapPin,
  Award,
  BarChart3,
  Database,
  RefreshCw,
  Satellite,
  CheckCircle2
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell
} from 'recharts';
import { yieldApi, districtApi } from '../services/api';
import { useLanguage } from '../contexts/LanguageContext';
import { useFarm } from '../contexts/FarmContext';
import { useAuth } from '../contexts/AuthContext';

export default function YieldPredictionPage() {
  const { lang } = useLanguage();
  const { currentDistrict } = useFarm();
  const { user } = useAuth();
  const isTamil = lang === 'ta';
  const activeDistrict = currentDistrict || user?.registered_location?.district || user?.district || 'Thanjavur';
  const activeState = user?.registered_location?.state || user?.state || 'Tamil Nadu';
  const activeCountry = user?.registered_location?.country || user?.country || 'India';

  const [analytics, setAnalytics] = useState(null);
  const [loadingAnalytics, setLoadingAnalytics] = useState(true);
  const [predicting, setPredicting] = useState(false);
  const [syncingNasa, setSyncingNasa] = useState(false);
  const [prediction, setPrediction] = useState(null);
  const [error, setError] = useState(null);
  const [dataTab, setDataTab] = useState('preview'); // 'preview' | 'stats'

  // Form state (defaults to India, Rice paddy, 2024)
  const [areaId, setAreaId] = useState(42);
  const [itemId, setItemId] = useState(4);
  const [year, setYear] = useState(2024);
  const [rainfall, setRainfall] = useState(1200);
  const [pesticides, setPesticides] = useState(25000);
  const [avgTemp, setAvgTemp] = useState(27.5);

  useEffect(() => {
    const loadData = async () => {
      try {
        setLoadingAnalytics(true);
        const res = await yieldApi.getAnalytics();
        setAnalytics(res.data);
        // Run initial prediction with default values
        const predRes = await yieldApi.predict({
          area_id: 42,
          item_id: 4,
          year: 2024,
          average_rain_fall_mm_per_year: 1200,
          pesticides_tonnes: 25000,
          avg_temp: 27.5
        });
        setPrediction(predRes.data);
      } catch (err) {
        setError(err.response?.data?.detail || 'Failed to load yield analytics');
      } finally {
        setLoadingAnalytics(false);
      }
    };
    loadData();
  }, []);

  const handleSyncNasaWeather = async () => {
    try {
      setSyncingNasa(true);
      setError(null);
      const res = await districtApi.getEnvironment(activeDistrict, activeState, activeCountry);
      const metrics = res.data?.metrics || {};
      const todayPred = res.data?.today_prediction || {};
      const tempVal = todayPred.temp_mean ?? metrics.temperature?.current_c ?? metrics.avg_temp_c;
      if (tempVal !== undefined && tempVal !== null) {
        setAvgTemp(Number(Number(tempVal).toFixed(1)));
      }
      const rain30d = metrics.rainfall?.recent_30d_mm ?? metrics.precipitation_30d_mm;
      const annualHist = metrics.rainfall?.historical_baseline_30d_mm
        ? Number(metrics.rainfall.historical_baseline_30d_mm) * 12
        : null;
      if (rain30d !== undefined && rain30d !== null) {
        const estAnnual = Math.round(Number(rain30d) * 12);
        setRainfall(estAnnual > 200 ? estAnnual : Math.round(annualHist || 950));
      }
    } catch (err) {
      console.warn('NASA weather sync note:', err);
      setError(isTamil ? 'நாசா வானிலை தரவைப் பெற முடியவில்லை.' : 'Could not fetch live NASA weather data.');
    } finally {
      setSyncingNasa(false);
    }
  };

  const handlePredict = async (e) => {
    e.preventDefault();
    try {
      setPredicting(true);
      setError(null);
      const res = await yieldApi.predict({
        area_id: Number(areaId),
        item_id: Number(itemId),
        year: Number(year),
        average_rain_fall_mm_per_year: Number(rainfall),
        pesticides_tonnes: Number(pesticides),
        avg_temp: Number(avgTemp)
      });
      setPrediction(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Prediction failed');
    } finally {
      setPredicting(false);
    }
  };

  const datasetInfo = analytics?.dataset_info || {};
  const modelComparison = analytics?.model_comparison || [];
  const featureImportance = analytics?.feature_importance || [];
  const cropStats = analytics?.crop_stats || [];
  const areas = analytics?.areas || [];
  const previewRows = analytics?.preview || [];
  const statistics = analytics?.statistics || {};

  return (
    <div className="space-y-4 sm:space-y-6 pb-12 max-w-7xl mx-auto">
      {/* Header */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-[#238636] flex items-center justify-center shrink-0 border border-emerald-200">
            <TrendingUp className="w-5 h-5 stroke-[2.2]" />
          </div>
          <div>
            <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
              {isTamil ? 'பயிர் விளைச்சல் கணிப்பு (ML)' : 'Crop Yield Prediction'}
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className="px-3 py-1.5 rounded-xl bg-emerald-50 text-[#238636] text-xs font-extrabold border border-emerald-200 flex items-center gap-1.5">
            <Award className="w-4 h-4" />
            <span>{analytics?.best_model?.algorithm || 'Random Forest'} • R² {analytics?.best_model?.r2_score || '0.9833'}</span>
          </span>
        </div>
      </div>

      {/* Main Grid: Prediction Form & Results */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 sm:gap-6">
        {/* Left: Input Form (5 cols) */}
        <form onSubmit={handlePredict} className="lg:col-span-5 bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-sm sm:text-base font-extrabold text-slate-900 flex items-center gap-2">
              <Wheat className="w-4 h-4 text-[#238636]" />
              <span>{isTamil ? 'விளைச்சல் கணிப்பு உள்ளீடுகள்' : 'Prediction Parameters'}</span>
            </h2>
            <button
              type="button"
              onClick={handleSyncNasaWeather}
              disabled={syncingNasa}
              className="text-[11px] font-bold px-2.5 py-1.5 rounded-lg bg-sky-50 text-sky-700 border border-sky-200 hover:bg-sky-100 transition flex items-center gap-1 cursor-pointer"
            >
              <Satellite className={`w-3.5 h-3.5 ${syncingNasa ? 'animate-spin' : ''}`} />
              <span>{isTamil ? `${activeDistrict} வானிலை` : `Sync ${activeDistrict}`}</span>
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="font-bold text-slate-700 flex items-center gap-1 mb-1">
                <MapPin className="w-3.5 h-3.5 text-slate-400" />
                <span>{isTamil ? 'பகுதி / நாடு (Area)' : 'Area / Region'}</span>
              </label>
              <select
                value={areaId}
                onChange={(e) => setAreaId(Number(e.target.value))}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 bg-white text-sm font-semibold focus:outline-none focus:border-[#238636]"
              >
                {areas.length > 0 ? (
                  areas.map((a) => (
                    <option key={a.area_id} value={a.area_id}>
                      {a.label} (#{a.area_id})
                    </option>
                  ))
                ) : (
                  <option value={42}>India (#42)</option>
                )}
              </select>
            </div>

            <div>
              <label className="font-bold text-slate-700 flex items-center gap-1 mb-1">
                <Wheat className="w-3.5 h-3.5 text-slate-400" />
                <span>{isTamil ? 'பயிர் வகை (Crop)' : 'Crop Type'}</span>
              </label>
              <select
                value={itemId}
                onChange={(e) => setItemId(Number(e.target.value))}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 bg-white text-sm font-semibold focus:outline-none focus:border-[#238636]"
              >
                {cropStats.length > 0 ? (
                  cropStats.map((c) => (
                    <option key={c.item_id} value={c.item_id}>
                      {isTamil ? c.crop_tamil : c.crop_name}
                    </option>
                  ))
                ) : (
                  <option value={4}>Rice, paddy</option>
                )}
              </select>
            </div>

            <div>
              <label className="font-bold text-slate-700 flex items-center gap-1 mb-1">
                <Calendar className="w-3.5 h-3.5 text-slate-400" />
                <span>{isTamil ? 'ஆண்டு (Year)' : 'Year'}</span>
              </label>
              <input
                type="number"
                min="1990"
                max="2035"
                value={year}
                onChange={(e) => setYear(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold focus:outline-none focus:border-[#238636]"
                required
              />
            </div>

            <div>
              <label className="font-bold text-slate-700 flex items-center gap-1 mb-1">
                <CloudRain className="w-3.5 h-3.5 text-sky-500" />
                <span>{isTamil ? 'மழைப்பொழிவு (mm/yr)' : 'Rainfall (mm/year)'}</span>
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                value={rainfall}
                onChange={(e) => setRainfall(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold focus:outline-none focus:border-[#238636]"
                required
              />
            </div>

            <div>
              <label className="font-bold text-slate-700 flex items-center gap-1 mb-1">
                <FlaskConical className="w-3.5 h-3.5 text-amber-500" />
                <span>{isTamil ? 'பூச்சிக்கொல்லி (Tonnes)' : 'Pesticides (Tonnes)'}</span>
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                value={pesticides}
                onChange={(e) => setPesticides(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold focus:outline-none focus:border-[#238636]"
                required
              />
            </div>

            <div>
              <label className="font-bold text-slate-700 flex items-center gap-1 mb-1">
                <Thermometer className="w-3.5 h-3.5 text-rose-500" />
                <span>{isTamil ? 'சராசரி வெப்பநிலை (°C)' : 'Avg Temp (°C)'}</span>
              </label>
              <input
                type="number"
                step="0.1"
                value={avgTemp}
                onChange={(e) => setAvgTemp(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold focus:outline-none focus:border-[#238636]"
                required
              />
            </div>
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-bold text-rose-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={predicting}
            className="w-full py-3 rounded-xl bg-[#238636] hover:bg-emerald-700 text-white font-extrabold text-sm shadow-sm transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60"
          >
            <RefreshCw className={`w-4 h-4 ${predicting ? 'animate-spin' : ''}`} />
            <span>{predicting ? (isTamil ? 'கணிக்கிறது...' : 'Predicting...') : (isTamil ? 'விளைச்சலைக் கணி (Predict Yield)' : 'Predict Crop Yield')}</span>
          </button>
        </form>

        {/* Right: Prediction Output & Dataset Metrics (7 cols) */}
        <div className="lg:col-span-7 space-y-4">
          {prediction && (
            <div className="bg-gradient-to-br from-emerald-800 via-[#238636] to-teal-700 rounded-2xl p-5 sm:p-6 text-white shadow-md space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-200 block">
                    {isTamil ? 'கணிக்கப்பட்ட பயிர் விளைச்சல்' : 'Predicted Crop Yield'}
                  </span>
                  <h3 className="text-lg sm:text-xl font-black mt-0.5">
                    {isTamil ? prediction.crop_tamil : prediction.crop_name} • {prediction.area_label} ({prediction.inputs.year})
                  </h3>
                </div>
                <span className={`px-3 py-1 rounded-full text-xs font-extrabold border ${
                  prediction.comparison_vs_avg_pct >= 0
                    ? 'bg-white/20 border-white/30 text-white'
                    : 'bg-amber-400/20 border-amber-300/40 text-amber-100'
                }`}>
                  {prediction.comparison_vs_avg_pct >= 0 ? '+' : ''}{prediction.comparison_vs_avg_pct}% vs Avg
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <div className="bg-white/10 backdrop-blur-xs rounded-xl p-3 border border-white/15">
                  <span className="text-[10px] font-bold uppercase text-emerald-200 block">hg / hectare</span>
                  <span className="text-lg sm:text-xl font-black mt-0.5 block">{prediction.predicted_hg_ha.toLocaleString()}</span>
                </div>
                <div className="bg-white/10 backdrop-blur-xs rounded-xl p-3 border border-white/15">
                  <span className="text-[10px] font-bold uppercase text-emerald-200 block">kg / hectare</span>
                  <span className="text-lg sm:text-xl font-black mt-0.5 block">{prediction.predicted_kg_ha.toLocaleString()}</span>
                </div>
                <div className="bg-white/15 backdrop-blur-xs rounded-xl p-3 border border-white/25">
                  <span className="text-[10px] font-bold uppercase text-emerald-100 block">tonnes / ha</span>
                  <span className="text-lg sm:text-xl font-black mt-0.5 block">{prediction.predicted_tonnes_ha}</span>
                </div>
                <div className="bg-white/10 backdrop-blur-xs rounded-xl p-3 border border-white/15">
                  <span className="text-[10px] font-bold uppercase text-emerald-200 block">tonnes / acre</span>
                  <span className="text-lg sm:text-xl font-black mt-0.5 block">{prediction.predicted_tonnes_acre}</span>
                </div>
              </div>

              <div className="flex items-center justify-between text-[11px] text-emerald-100 pt-1 border-t border-white/15">
                <span className="flex items-center gap-1.5 font-semibold">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  {prediction.engine}
                </span>
                <span className="font-mono font-bold">R² = {prediction.model_r2_score}</span>
              </div>
            </div>
          )}

          {/* Dataset Information KPI Cards */}
          <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-3">
            <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
              <Database className="w-4 h-4 text-[#238636]" />
              <span>{isTamil ? 'சுத்திகரிக்கப்பட்ட தரவுத்தொகுப்பு விவரம்' : 'Cleaned Dataset Summary'}</span>
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-[10px] font-bold text-slate-500 uppercase block">Clean Rows</span>
                <span className="text-lg font-black text-slate-900 mt-0.5 block">{datasetInfo.clean_rows?.toLocaleString() || '25,932'}</span>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-[10px] font-bold text-slate-500 uppercase block">Duplicates Removed</span>
                <span className="text-lg font-black text-emerald-700 mt-0.5 block">{datasetInfo.duplicates_removed?.toLocaleString() || '2,310'}</span>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-[10px] font-bold text-slate-500 uppercase block">Features / Cols</span>
                <span className="text-lg font-black text-slate-900 mt-0.5 block">{datasetInfo.columns || 7}</span>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-[10px] font-bold text-slate-500 uppercase block">Missing Values</span>
                <span className="text-lg font-black text-emerald-700 mt-0.5 block">{datasetInfo.missing_values ?? 0}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Model Comparison & Feature Importance */}
      {!loadingAnalytics && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 sm:gap-6">
          {/* Model Performance Comparison */}
          <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm sm:text-base font-extrabold text-slate-900 flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-[#238636]" />
                <span>{isTamil ? 'மாதிரி செயல்திறன் ஒப்பீடு (R² Score)' : 'Model Comparison (R² Score)'}</span>
              </h3>
              <span className="text-[11px] font-bold px-2.5 py-1 rounded-lg bg-emerald-50 text-[#238636] border border-emerald-200">
                Best: {analytics?.best_model?.algorithm}
              </span>
            </div>

            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={modelComparison} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                  <XAxis type="number" domain={[0, 1]} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="algorithm" width={130} tick={{ fontSize: 11, fontWeight: 600 }} />
                  <Tooltip formatter={(val) => [`R² = ${val}`, 'Score']} />
                  <Bar dataKey="r2_score" radius={[0, 6, 6, 0]}>
                    {modelComparison.map((entry, idx) => (
                      <Cell key={idx} fill={idx === 0 ? '#238636' : '#64748b'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                    <th className="py-2 pr-2">Model</th>
                    <th className="py-2 px-2 text-right">R² Score</th>
                    <th className="py-2 px-2 text-right">MAE (hg/ha)</th>
                    <th className="py-2 pl-2 text-right">RMSE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {modelComparison.map((m, i) => (
                    <tr key={m.algorithm} className={i === 0 ? 'bg-emerald-50/60 font-bold' : ''}>
                      <td className="py-2 pr-2 text-slate-800">{m.algorithm} {i === 0 ? '✅' : ''}</td>
                      <td className="py-2 px-2 text-right font-mono">{m.r2_score}</td>
                      <td className="py-2 px-2 text-right font-mono">{m.mae_hg_ha.toLocaleString()}</td>
                      <td className="py-2 pl-2 text-right font-mono">{m.rmse_hg_ha.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Feature Importance */}
          <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
            <h3 className="text-sm sm:text-base font-extrabold text-slate-900 flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-[#238636]" />
              <span>{isTamil ? 'முக்கிய காரணிகள் (Feature Importance)' : 'Feature Importance (Random Forest)'}</span>
            </h3>

            <div className="space-y-3 pt-1">
              {featureImportance.map((f) => (
                <div key={f.feature} className="space-y-1">
                  <div className="flex justify-between text-xs font-bold text-slate-700">
                    <span>{f.label}</span>
                    <span className="font-mono text-[#238636]">{f.importance_pct}%</span>
                  </div>
                  <div className="w-full bg-slate-100 rounded-full h-2.5 overflow-hidden">
                    <div
                      className="bg-[#238636] h-2.5 rounded-full transition-all duration-500"
                      style={{ width: `${f.importance_pct}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Dataset Preview & Statistics */}
      {!loadingAnalytics && (
        <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center justify-between flex-wrap gap-2 border-b border-slate-100 pb-3">
            <h3 className="text-sm sm:text-base font-extrabold text-slate-900">
              {isTamil ? 'தரவுத்தொகுப்பு ஆய்வு' : 'Dataset Explorer'}
            </h3>
            <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl text-xs font-bold">
              <button
                type="button"
                onClick={() => setDataTab('preview')}
                className={`px-3 py-1.5 rounded-lg transition cursor-pointer ${
                  dataTab === 'preview' ? 'bg-white text-[#238636] shadow-2xs' : 'text-slate-600'
                }`}
              >
                {isTamil ? 'மாதிரி தரவு (Preview)' : 'Dataset Preview'}
              </button>
              <button
                type="button"
                onClick={() => setDataTab('stats')}
                className={`px-3 py-1.5 rounded-lg transition cursor-pointer ${
                  dataTab === 'stats' ? 'bg-white text-[#238636] shadow-2xs' : 'text-slate-600'
                }`}
              >
                {isTamil ? 'புள்ளிவிவரம் (Statistics)' : 'Statistics'}
              </button>
            </div>
          </div>

          {dataTab === 'preview' ? (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                    <th className="py-2 pr-3">Area</th>
                    <th className="py-2 px-3">Crop</th>
                    <th className="py-2 px-3 text-right">Year</th>
                    <th className="py-2 px-3 text-right">Yield (hg/ha)</th>
                    <th className="py-2 px-3 text-right">Rainfall (mm)</th>
                    <th className="py-2 px-3 text-right">Pesticides (t)</th>
                    <th className="py-2 pl-3 text-right">Temp (°C)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {previewRows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-slate-50">
                      <td className="py-2 pr-3 font-semibold text-slate-800">{row.area_label}</td>
                      <td className="py-2 px-3 font-semibold text-emerald-800">{row.crop_name}</td>
                      <td className="py-2 px-3 text-right font-mono">{row.year}</td>
                      <td className="py-2 px-3 text-right font-mono font-bold">{row.hg_ha_yield.toLocaleString()}</td>
                      <td className="py-2 px-3 text-right font-mono">{row.rainfall_mm}</td>
                      <td className="py-2 px-3 text-right font-mono">{row.pesticides_tonnes}</td>
                      <td className="py-2 pl-3 text-right font-mono">{row.avg_temp_c}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                    <th className="py-2 pr-3">Feature</th>
                    <th className="py-2 px-3 text-right">Count</th>
                    <th className="py-2 px-3 text-right">Mean</th>
                    <th className="py-2 px-3 text-right">Min</th>
                    <th className="py-2 px-3 text-right">50% (Median)</th>
                    <th className="py-2 pl-3 text-right">Max</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.entries(statistics).map(([col, vals]) => (
                    <tr key={col} className="hover:bg-slate-50">
                      <td className="py-2 pr-3 font-bold text-slate-800">{col}</td>
                      <td className="py-2 px-3 text-right font-mono">{vals.count?.toLocaleString()}</td>
                      <td className="py-2 px-3 text-right font-mono">{vals.mean?.toLocaleString()}</td>
                      <td className="py-2 px-3 text-right font-mono">{vals.min?.toLocaleString()}</td>
                      <td className="py-2 px-3 text-right font-mono">{vals['50%']?.toLocaleString()}</td>
                      <td className="py-2 pl-3 text-right font-mono">{vals.max?.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

