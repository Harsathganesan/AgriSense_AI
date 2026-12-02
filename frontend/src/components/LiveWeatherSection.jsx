import React, { useState, useEffect } from 'react';
import {
  CloudRain,
  Droplets,
  Thermometer,
  Umbrella,
  Calendar,
  RefreshCw,
  Clock,
  CheckCircle2,
  AlertTriangle,
  PauseCircle,
  MapPin
} from 'lucide-react';
import {
  ResponsiveContainer,
  ComposedChart,
  BarChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid
} from 'recharts';
import { weatherApi } from '../services/api';

function formatDefaultDates() {
  // Default 14-day window ending 5 days ago (matching Open-Meteo archive availability)
  const now = new Date();
  const end = new Date(now.getTime() - 5 * 86400000);
  const start = new Date(end.getTime() - 14 * 86400000);
  const fmt = (d) => d.toISOString().slice(0, 10);
  return { start: fmt(start), end: fmt(end) };
}

export default function LiveWeatherSection({
  lat,
  lon,
  locationLabel,
  soilMoisturePct,
  cropName,
  cropDailyWaterMm = 5.0,
  lang = 'en',
  externalForecast = null,
  externalLoading = false,
  externalError = '',
  onRefreshForecast = null
}) {
  const isTamil = lang === 'ta';
  const defaults = formatDefaultDates();

  const [internalForecast, setInternalForecast] = useState(null);
  const [historyData, setHistoryData] = useState(null);
  const [internalLoading, setInternalLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [internalError, setInternalError] = useState('');
  const [historyError, setHistoryError] = useState('');
  const [startDate, setStartDate] = useState(defaults.start);
  const [endDate, setEndDate] = useState(defaults.end);

  const forecastData = externalForecast || internalForecast;
  const loadingForecast = onRefreshForecast ? externalLoading : internalLoading;
  const forecastError = onRefreshForecast ? externalError : internalError;

  const fetchForecast = async () => {
    if (onRefreshForecast) {
      return onRefreshForecast();
    }
    if (lat === undefined || lon === undefined || lat === null || lon === null) return;
    try {
      setInternalLoading(true);
      setInternalError('');
      const res = await weatherApi.getForecast(lat, lon, {
        soilMoisturePct,
        cropName,
        cropDailyWaterMm
      });
      setInternalForecast(res.data);
    } catch (err) {
      setInternalError(
        err.response?.data?.detail ||
          (isTamil ? 'நேரலை வானிலை தரவைப் பெற முடியவில்லை.' : 'Unable to fetch live Open-Meteo weather data.')
      );
    } finally {
      setInternalLoading(false);
    }
  };

  const fetchHistorical = async (sDate = startDate, eDate = endDate) => {
    if (lat === undefined || lon === undefined || lat === null || lon === null) return;
    try {
      setLoadingHistory(true);
      setHistoryError('');
      const res = await weatherApi.getHistorical(lat, lon, sDate, eDate);
      setHistoryData(res.data);
    } catch (err) {
      setHistoryError(
        err.response?.data?.detail ||
          (isTamil ? 'கடந்த கால மழை தரவைப் பெற முடியவில்லை.' : 'Unable to fetch historical rainfall records.')
      );
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    if (!onRefreshForecast) {
      fetchForecast();
    }
    fetchHistorical(startDate, endDate);
  }, [lat, lon, cropName, soilMoisturePct]);

  const current = forecastData?.current || {};
  const hourly24 = forecastData?.hourly_24h || [];
  const daily7 = forecastData?.daily_7d || [];
  const next24Summary = forecastData?.next_24h_summary || {};
  const irrigation = forecastData?.irrigation_recommendation || null;
  const lastUpdated = forecastData?.metadata?.last_updated_utc
    ? new Date(forecastData.metadata.last_updated_utc).toLocaleTimeString()
    : null;

  const irrigateStyle =
    irrigation?.action === 'postpone'
      ? 'bg-emerald-50 border-emerald-300 text-emerald-900'
      : irrigation?.action === 'delay'
      ? 'bg-sky-50 border-sky-300 text-sky-900'
      : irrigation?.action === 'irrigate'
      ? 'bg-amber-50 border-amber-300 text-amber-900'
      : 'bg-slate-50 border-slate-300 text-slate-900';

  return (
    <div className="bg-white rounded-2xl sm:rounded-3xl p-4 sm:p-6 border border-slate-200 shadow-sm space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 border border-sky-200 flex items-center justify-center shrink-0">
            <CloudRain className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-slate-900 tracking-tight flex items-center gap-2 flex-wrap">
              <span>{isTamil ? 'நேரலை வானிலை & ஸ்மார்ட் பாசனம்' : 'Live Open-Meteo Weather & Smart Irrigation'}</span>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-100 text-sky-800 border border-sky-200">
                Open-Meteo Model
              </span>
            </h2>
            <div className="flex items-center gap-2 text-[11px] text-slate-500 mt-0.5 flex-wrap">
              <span className="flex items-center gap-1 font-semibold text-slate-700">
                <MapPin className="w-3 h-3 text-[#238636]" />
                {locationLabel} ({Number(lat).toFixed(4)}°N, {Number(lon).toFixed(4)}°E)
              </span>
              {lastUpdated && (
                <span className="flex items-center gap-1 text-slate-400">
                  <Clock className="w-3 h-3" />
                  {isTamil ? `புதுப்பிப்பு: ${lastUpdated}` : `Updated: ${lastUpdated}`}
                </span>
              )}
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => {
            fetchForecast();
            fetchHistorical();
          }}
          disabled={loadingForecast}
          className="self-start sm:self-auto px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-bold text-slate-700 flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loadingForecast ? 'animate-spin' : ''}`} />
          <span>{isTamil ? 'புதுப்பி' : 'Refresh'}</span>
        </button>
      </div>

      {forecastError && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-bold text-rose-700 flex items-center justify-between gap-2">
          <span>{forecastError}</span>
          <button type="button" onClick={fetchForecast} className="underline cursor-pointer">
            {isTamil ? 'மீண்டும் முயற்சி' : 'Retry'}
          </button>
        </div>
      )}

      {/* Current Weather 4-Card Row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="p-3.5 rounded-2xl bg-sky-50/70 border border-sky-200/80">
          <div className="flex items-center justify-between text-[11px] font-bold text-sky-800 uppercase">
            <span>{isTamil ? 'தற்போதைய மழை (Precip)' : 'Current Precipitation'}</span>
            <CloudRain className="w-4 h-4 text-sky-600" />
          </div>
          <div className="text-2xl font-black text-slate-900 mt-1.5">
            {current.precipitation_mm ?? 0} <span className="text-xs font-bold text-slate-500">mm</span>
          </div>
          <span className="text-[10px] font-semibold text-sky-700 block mt-1">
            {isTamil ? `மழை (Rain): ${current.rain_mm ?? 0} mm` : `Rain: ${current.rain_mm ?? 0} mm • Model Estimate`}
          </span>
        </div>

        <div className="p-3.5 rounded-2xl bg-amber-50/70 border border-amber-200/80">
          <div className="flex items-center justify-between text-[11px] font-bold text-amber-800 uppercase">
            <span>{isTamil ? 'வெப்பநிலை' : 'Temperature'}</span>
            <Thermometer className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-black text-slate-900 mt-1.5">
            {current.temperature_c ?? '--'} <span className="text-xs font-bold text-slate-500">°C</span>
          </div>
          <span className="text-[10px] font-semibold text-amber-800 block mt-1">
            {isTamil ? current.condition_ta : current.condition_en}
          </span>
        </div>

        <div className="p-3.5 rounded-2xl bg-teal-50/70 border border-teal-200/80">
          <div className="flex items-center justify-between text-[11px] font-bold text-teal-800 uppercase">
            <span>{isTamil ? 'காற்று ஈரப்பதம்' : 'Relative Humidity'}</span>
            <Droplets className="w-4 h-4 text-teal-600" />
          </div>
          <div className="text-2xl font-black text-slate-900 mt-1.5">
            {current.relative_humidity_pct ?? '--'} <span className="text-xs font-bold text-slate-500">%</span>
          </div>
          <span className="text-[10px] font-semibold text-teal-800 block mt-1">
            {isTamil ? 'தற்போதைய கணிப்பு' : 'Open-Meteo Current'}
          </span>
        </div>

        <div className="p-3.5 rounded-2xl bg-indigo-50/70 border border-indigo-200/80">
          <div className="flex items-center justify-between text-[11px] font-bold text-indigo-800 uppercase">
            <span>{isTamil ? 'அடுத்த 24 மணி மழை' : 'Next 24h Rainfall'}</span>
            <Umbrella className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="text-2xl font-black text-slate-900 mt-1.5">
            {next24Summary.total_rainfall_mm ?? 0} <span className="text-xs font-bold text-slate-500">mm</span>
          </div>
          <span className="text-[10px] font-semibold text-indigo-800 block mt-1">
            {isTamil
              ? `அதிகபட்ச வாய்ப்பு: ${next24Summary.max_rain_probability_pct ?? 0}%`
              : `Max Prob: ${next24Summary.max_rain_probability_pct ?? 0}% (Forecast)`}
          </span>
        </div>
      </div>

      {/* Smart Irrigation Recommendation */}
      {irrigation && (
        <div className={`p-4 rounded-2xl border space-y-2 ${irrigateStyle}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-extrabold text-sm">
              {irrigation.action === 'postpone' ? (
                <PauseCircle className="w-5 h-5 text-emerald-700 shrink-0" />
              ) : irrigation.action === 'irrigate' ? (
                <AlertTriangle className="w-5 h-5 text-amber-700 shrink-0" />
              ) : (
                <CheckCircle2 className="w-5 h-5 text-sky-700 shrink-0" />
              )}
              <span>
                {isTamil ? 'ஸ்மார்ட் பாசன பரிந்துரை:' : 'Smart Irrigation Recommendation:'}{' '}
                {isTamil ? irrigation.badge_ta : irrigation.badge_en}
              </span>
            </div>
            <div className="flex items-center gap-2 text-[11px] font-bold flex-wrap">
              <span className="px-2.5 py-0.5 rounded-full bg-white/80 border border-current/20">
                24h Rain: {irrigation.expected_rainfall_24h_mm} mm
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-white/80 border border-current/20">
                72h Rain: {irrigation.expected_rainfall_72h_mm} mm
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-white/80 border border-current/20">
                Soil Moisture: {irrigation.soil_moisture_pct !== null ? `${irrigation.soil_moisture_pct}%` : 'N/A'}
              </span>
            </div>
          </div>
          <p className="text-xs leading-relaxed font-medium">
            {isTamil ? irrigation.reason_ta : irrigation.reason_en}
          </p>
          <div className="text-[10px] opacity-80 flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-current/10">
            <span>Soil Source: {irrigation.soil_moisture_source}</span>
            <span>{irrigation.forecast_disclaimer}</span>
          </div>
        </div>
      )}

      {/* Hourly Rainfall (mm) & Rain Probability (%) - Next 24h */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded-2xl border border-slate-200 bg-slate-50/40 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-xs sm:text-sm font-extrabold text-slate-900">
              {isTamil ? 'மணிநேர மழை & வாய்ப்பு (அடுத்த 24 மணி)' : 'Hourly Rainfall (mm) & Probability (%) — Next 24h'}
            </h3>
            <span className="text-[10px] font-bold text-sky-700 bg-sky-50 px-2 py-0.5 rounded border border-sky-200">
              Forecast
            </span>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={hourly24} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="hour_label" tick={{ fontSize: 10 }} interval={2} />
                <YAxis yAxisId="left" tick={{ fontSize: 10 }} />
                <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar yAxisId="left" dataKey="precipitation_mm" name="Rainfall (mm)" fill="#0284c7" radius={[4, 4, 0, 0]} />
                <Line yAxisId="right" type="monotone" dataKey="rain_probability_pct" name="Probability (%)" stroke="#6366f1" strokeWidth={2} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 7-Day Daily Rainfall Forecast */}
        <div className="p-4 rounded-2xl border border-slate-200 bg-slate-50/40 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-xs sm:text-sm font-extrabold text-slate-900">
              {isTamil ? '7-நாள் தினசரி மழை முன்னறிவிப்பு' : '7-Day Daily Rainfall Forecast'}
            </h3>
            <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
              7-Day Model
            </span>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={daily7} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="total_rainfall_mm" name="Daily Rainfall (mm)" fill="#238636" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Historical Rainfall Archive Explorer */}
      <div className="p-4 rounded-2xl border border-slate-200 bg-slate-50/40 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-slate-600" />
            <h3 className="text-xs sm:text-sm font-extrabold text-slate-900">
              {isTamil ? 'கடந்த கால மழைப்பொழிவு (Historical Archive)' : 'Historical Rainfall Records (Open-Meteo Archive)'}
            </h3>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-200 text-slate-700">
              Historical Data
            </span>
          </div>

          <div className="flex items-center gap-2 flex-wrap text-xs">
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white font-semibold"
            />
            <span className="text-slate-400 font-bold">→</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white font-semibold"
            />
            <button
              type="button"
              onClick={() => fetchHistorical(startDate, endDate)}
              disabled={loadingHistory}
              className="px-3 py-1.5 rounded-lg bg-[#238636] text-white font-bold hover:bg-emerald-700 transition cursor-pointer disabled:opacity-60"
            >
              {loadingHistory ? '...' : (isTamil ? 'பார்' : 'Load')}
            </button>
          </div>
        </div>

        {historyError && (
          <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs font-bold text-rose-700">
            {historyError}
          </div>
        )}

        {historyData && (
          <>
            <div className="flex flex-wrap items-center gap-3 text-xs font-bold text-slate-700">
              <span>Total: {historyData.summary?.total_rainfall_mm ?? 0} mm</span>
              <span>•</span>
              <span>Rainy Days: {historyData.summary?.rainy_days_count ?? 0} / {historyData.summary?.days_count ?? 0}</span>
            </div>
            <div className="h-48 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={historyData.records || []} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="precipitation_mm" name="Historical Rainfall (mm)" fill="#475569" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

