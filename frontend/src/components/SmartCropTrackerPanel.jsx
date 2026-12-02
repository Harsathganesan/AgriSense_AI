import React, { useState, useEffect } from 'react';
import {
  Droplets,
  CloudRain,
  Thermometer,
  FlaskConical,
  CheckCircle2,
  Sliders,
  RefreshCw,
  Calendar,
  Bell
} from 'lucide-react';
import { cropTrackerApi } from '../services/api';

export default function SmartCropTrackerPanel({
  cropId,
  cropName,
  district,
  soilType,
  acres,
  totalDays,
  lang = 'en'
}) {
  const isTamil = lang === 'ta';

  const [trackerData, setTrackerData] = useState(null);
  const [versions, setVersions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  const [taskFilter, setTaskFilter] = useState('all'); // all, watering, fertilizer, maintenance, completed
  const [activeTab, setActiveTab] = useState('schedule'); // schedule, sensors, history

  const [thresholdMm, setThresholdMm] = useState(20);
  const [showTestTools, setShowTestTools] = useState(false);
  const [overrideMoisture, setOverrideMoisture] = useState('');
  const [testRainInput, setTestRainInput] = useState('');

  const loadTracker = async () => {
    if (!cropId || !cropName) return;
    try {
      setLoading(true);
      setError('');
      try {
        const res = await cropTrackerApi.getSchedule(cropId);
        setTrackerData(res.data);
        setThresholdMm(res.data?.tracker?.rainfall_threshold_mm ?? 20);
        const histRes = await cropTrackerApi.getScheduleHistory(cropId);
        setVersions(histRes.data?.versions || []);
      } catch (_) {
        await cropTrackerApi.start(cropId, {
          crop_name: cropName,
          district: district || 'Thanjavur',
          soil_type: soilType || 'Red Sandy Loam',
          acres: Number(acres) || 1.0,
          total_days: totalDays || undefined,
          rainfall_threshold_mm: 20.0
        });
        const res = await cropTrackerApi.getSchedule(cropId);
        setTrackerData(res.data);
        const histRes = await cropTrackerApi.getScheduleHistory(cropId);
        setVersions(histRes.data?.versions || []);
      }
    } catch (err) {
      setError(err.response?.data?.detail || (isTamil ? 'தகவலை ஏற்ற முடியவில்லை.' : 'Could not load crop schedule.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTracker();
  }, [cropId, cropName, district]);

  const handleCheckRain = async (customRainMm = null) => {
    try {
      setEvaluating(true);
      setError('');
      setStatusMsg('');
      const payload = {};
      if (customRainMm !== null && customRainMm !== '' && !isNaN(Number(customRainMm))) {
        payload.rainfall_mm = Number(customRainMm);
        payload.source = 'Manual Test';
      }
      const res = await cropTrackerApi.evaluateRainfall(cropId, payload);
      if (res.data?.weather_unavailable) {
        setError(res.data.warning);
      } else if (res.data?.triggered) {
        setStatusMsg(
          isTamil
            ? `கனமழை (${res.data.event?.rainfall_mm} மி.மீ) பதிவானது! அட்டவணை தானாக மாற்றப்பட்டுள்ளது.`
            : `Heavy rain (${res.data.event?.rainfall_mm} mm) detected — your schedule has been updated automatically.`
        );
      } else {
        setStatusMsg(
          isTamil
            ? `மழை ${res.data?.rainfall_mm ?? 0} மி.மீ (20 மி.மீ-க்கு குறைவு) — அட்டவணையில் மாற்றமில்லை.`
            : `Rainfall is ${res.data?.rainfall_mm ?? 0} mm (under ${res.data?.threshold_mm ?? 20} mm) — schedule stays the same.`
        );
      }
      await loadTracker();
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not check rainfall.');
    } finally {
      setEvaluating(false);
    }
  };

  const handleSensorOverride = async (e) => {
    e.preventDefault();
    if (overrideMoisture === '') return;
    try {
      setEvaluating(true);
      await cropTrackerApi.sensorOverride(cropId, { soil_moisture_pct: Number(overrideMoisture) });
      setStatusMsg(isTamil ? 'மண் ஈரப்பதம் புதுப்பிக்கப்பட்டது.' : 'Soil moisture updated.');
      setOverrideMoisture('');
      await loadTracker();
    } catch (_) {
      setError('Could not update sensor.');
    } finally {
      setEvaluating(false);
    }
  };

  const handleThresholdSave = async () => {
    try {
      await cropTrackerApi.updateSettings(cropId, { rainfall_threshold_mm: Number(thresholdMm) });
      setStatusMsg(isTamil ? `மழை அளவு வரம்பு ${thresholdMm} மி.மீ சேமிக்கப்பட்டது.` : `Rain limit saved (${thresholdMm} mm).`);
      await loadTracker();
    } catch (_) {
      setError('Could not save rain limit.');
    }
  };

  const handleCompleteTask = async (taskId) => {
    try {
      await cropTrackerApi.completeTask(cropId, taskId);
      await loadTracker();
    } catch (_) {
      setError('Could not update task.');
    }
  };

  const tracker = trackerData?.tracker || {};
  const tasks = trackerData?.tasks || [];
  const sensor = trackerData?.latest_sensor || {};
  const events = trackerData?.rainfall_events || [];
  const notifications = trackerData?.notifications || [];

  const nextWater = tasks.find((t) => t.activity_type === 'watering' && t.status !== 'completed');
  const nextFert = tasks.find((t) => t.activity_type === 'fertilizer' && t.status !== 'completed');
  const moistureOk = (sensor.soil_moisture_pct ?? 22) >= 20;

  const filteredTasks = tasks.filter((t) => {
    if (taskFilter === 'all') return true;
    if (taskFilter === 'watering') return t.activity_type === 'watering';
    if (taskFilter === 'fertilizer') return t.activity_type === 'fertilizer';
    if (taskFilter === 'maintenance') return ['maintenance', 'weed_management', 'harvest'].includes(t.activity_type);
    if (taskFilter === 'completed') return t.status === 'completed';
    return true;
  });

  return (
    <div className="space-y-4">
      {/* 1. Simple 4-Card Farm Snapshot */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500">
            <span>{isTamil ? 'மண் ஈரப்பதம்' : 'Soil Moisture'}</span>
            <Droplets className="w-4 h-4 text-teal-600" />
          </div>
          <div className="text-2xl font-black text-slate-900 mt-1">
            {sensor.soil_moisture_pct ?? '--'}%
          </div>
          <span className={`text-[11px] font-bold ${moistureOk ? 'text-emerald-700' : 'text-amber-700'}`}>
            {moistureOk ? (isTamil ? 'போதுமான ஈரம்' : 'Moisture Good') : (isTamil ? 'தண்ணீர் தேவை' : 'Needs Water')}
          </span>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500">
            <span>{isTamil ? 'இன்றைய மழை' : "Today's Rain"}</span>
            <CloudRain className="w-4 h-4 text-sky-600" />
          </div>
          <div className="text-2xl font-black text-slate-900 mt-1">
            {sensor.rainfall_mm ?? 0} <span className="text-xs font-bold text-slate-500">mm</span>
          </div>
          <button
            type="button"
            onClick={() => handleCheckRain(null)}
            disabled={evaluating || loading}
            className="mt-1 text-[11px] font-extrabold text-[#238636] hover:underline flex items-center gap-1 cursor-pointer"
          >
            <RefreshCw className={`w-3 h-3 ${evaluating ? 'animate-spin' : ''}`} />
            <span>{isTamil ? 'மழையைச் சரிபார்' : 'Check Live Rain'}</span>
          </button>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500">
            <span>{isTamil ? 'அடுத்த பாசனம்' : 'Next Watering'}</span>
            <Calendar className="w-4 h-4 text-sky-600" />
          </div>
          <div className="text-base sm:text-lg font-black text-slate-900 mt-1.5">
            {nextWater?.current_scheduled_date || '--'}
          </div>
          <span className="text-[11px] text-slate-500 font-semibold">
            {nextWater ? `${nextWater.water_quantity_mm} mm` : (isTamil ? 'முடிந்தது' : 'All Done')}
          </span>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-bold text-slate-500">
            <span>{isTamil ? 'அடுத்த உரம்' : 'Next Fertilizer'}</span>
            <FlaskConical className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-base sm:text-lg font-black text-slate-900 mt-1.5">
            {nextFert?.current_scheduled_date || '--'}
          </div>
          <span className="text-[11px] text-slate-500 font-semibold truncate block">
            {nextFert?.fertilizer_type || (isTamil ? 'முடிந்தது' : 'All Done')}
          </span>
        </div>
      </div>

      {statusMsg && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-xs font-bold text-emerald-900">
          ✅ {statusMsg}
        </div>
      )}
      {error && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-xs font-bold text-rose-700">
          ⚠️ {error}
        </div>
      )}

      {/* 2. Clean 3-Tab Workspace */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl text-xs font-bold overflow-x-auto">
            <button
              type="button"
              onClick={() => setActiveTab('schedule')}
              className={`px-3 py-1.5 rounded-lg whitespace-nowrap cursor-pointer ${
                activeTab === 'schedule' ? 'bg-white text-[#238636] shadow-2xs' : 'text-slate-600'
              }`}
            >
              📋 {isTamil ? 'செய்ய வேண்டியவை' : 'To-Do Schedule'}
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('sensors')}
              className={`px-3 py-1.5 rounded-lg whitespace-nowrap cursor-pointer ${
                activeTab === 'sensors' ? 'bg-white text-[#238636] shadow-2xs' : 'text-slate-600'
              }`}
            >
              🌡️ {isTamil ? 'வயல் சென்சார்கள்' : 'Farm Sensors'}
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('history')}
              className={`px-3 py-1.5 rounded-lg whitespace-nowrap cursor-pointer ${
                activeTab === 'history' ? 'bg-white text-[#238636] shadow-2xs' : 'text-slate-600'
              }`}
            >
              🔔 {isTamil ? `மழை மாற்றம் (${events.length})` : `Rain Updates (${events.length})`}
            </button>
          </div>

          <span className="text-[11px] font-semibold text-slate-400">
            {tracker.planting_date || '--'} → {tracker.harvest_date || '--'}
          </span>
        </div>

        {/* TAB 1: Beginner-Friendly Checklist */}
        {activeTab === 'schedule' && (
          <div className="space-y-3">
            <div className="flex items-center gap-1.5 flex-wrap text-xs font-bold">
              {[
                { id: 'all', label: isTamil ? 'அனைத்தும்' : 'All' },
                { id: 'watering', label: isTamil ? '💧 தண்ணீர்' : '💧 Water' },
                { id: 'fertilizer', label: isTamil ? '🧪 உரம்' : '🧪 Fertilizer' },
                { id: 'maintenance', label: isTamil ? '🌱 பராமரிப்பு' : '🌱 Care & Harvest' },
                { id: 'completed', label: isTamil ? '✅ முடிந்தது' : '✅ Done' }
              ].map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setTaskFilter(f.id)}
                  className={`px-3 py-1.5 rounded-xl border cursor-pointer ${
                    taskFilter === f.id
                      ? 'bg-[#238636] text-white border-[#238636]'
                      : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>

            <div className="space-y-2.5 max-h-[460px] overflow-y-auto pr-1">
              {filteredTasks.map((t) => {
                const moved = t.original_scheduled_date !== t.current_scheduled_date;
                const icon =
                  t.activity_type === 'watering'
                    ? '💧'
                    : t.activity_type === 'fertilizer'
                    ? '🧪'
                    : t.activity_type === 'harvest'
                    ? '🌾'
                    : '🌱';

                return (
                  <div
                    key={t.task_id}
                    className={`p-3.5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                      t.status === 'completed'
                        ? 'bg-emerald-50/40 border-emerald-200 opacity-75'
                        : t.status === 'postponed'
                        ? 'bg-amber-50/70 border-amber-200'
                        : 'bg-slate-50/70 border-slate-200'
                    }`}
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap text-xs">
                        <span className="font-extrabold text-slate-900">
                          {icon} Day {t.day_number} • {t.current_scheduled_date}
                        </span>
                        {moved && (
                          <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[10px] font-bold">
                            {isTamil ? `மாற்றப்பட்டது (முன்பு: ${t.original_scheduled_date})` : `Moved from ${t.original_scheduled_date}`}
                          </span>
                        )}
                        {t.status === 'completed' && (
                          <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[10px] font-bold">
                            ✓ {isTamil ? 'முடிந்தது' : 'Done'}
                          </span>
                        )}
                      </div>

                      <p className="text-sm font-bold text-slate-800">
                        {isTamil && t.description_ta ? t.description_ta : t.description}
                        {t.water_quantity_mm ? ` — ${t.water_quantity_mm} mm` : ''}
                      </p>

                      {t.adjustment_reason && (
                        <p className="text-xs text-amber-900 font-medium">
                          🌧️ {isTamil && t.adjustment_reason_ta ? t.adjustment_reason_ta : t.adjustment_reason}
                        </p>
                      )}
                    </div>

                    {t.status !== 'completed' && (
                      <button
                        type="button"
                        onClick={() => handleCompleteTask(t.task_id)}
                        className="self-start sm:self-center px-3.5 py-2 rounded-xl bg-white border border-emerald-300 text-emerald-800 hover:bg-emerald-50 text-xs font-extrabold shrink-0 cursor-pointer flex items-center gap-1.5"
                      >
                        <CheckCircle2 className="w-4 h-4" />
                        <span>{isTamil ? 'முடிந்தது' : 'Mark Done'}</span>
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* TAB 2: Simple Virtual Sensors + Collapsible Test Controls */}
        {activeTab === 'sensors' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-purple-50 text-purple-800 border border-purple-200">
                {sensor.simulation_label || 'Virtual / Simulated Farm Conditions'}
              </span>
              <button
                type="button"
                onClick={() => setShowTestTools(!showTestTools)}
                className="text-xs font-bold text-slate-600 hover:text-slate-900 flex items-center gap-1 cursor-pointer"
              >
                <Sliders className="w-3.5 h-3.5" />
                <span>{showTestTools ? 'Hide Test Tools' : 'Test Rain / Settings'}</span>
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
              <div className="p-3.5 rounded-xl bg-teal-50/70 border border-teal-200">
                <span className="text-[11px] font-bold text-teal-800 block">Soil Moisture</span>
                <span className="text-xl font-black text-slate-900 mt-1 block">{sensor.soil_moisture_pct ?? '--'}%</span>
              </div>
              <div className="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200">
                <span className="text-[11px] font-bold text-amber-800 block">Temperature</span>
                <span className="text-xl font-black text-slate-900 mt-1 block">{sensor.temperature_c ?? '--'}°C</span>
              </div>
              <div className="p-3.5 rounded-xl bg-sky-50/70 border border-sky-200">
                <span className="text-[11px] font-bold text-sky-800 block">Humidity</span>
                <span className="text-xl font-black text-slate-900 mt-1 block">{sensor.humidity_pct ?? '--'}%</span>
              </div>
              <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200">
                <span className="text-[11px] font-bold text-emerald-800 block">Soil pH</span>
                <span className="text-xl font-black text-slate-900 mt-1 block">{sensor.soil_ph ?? '6.6'}</span>
              </div>
            </div>

            {showTestTools && (
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <form onSubmit={handleSensorOverride} className="flex gap-2 items-center">
                  <input
                    type="number"
                    step="0.1"
                    placeholder="Set Moisture % (e.g. 15)"
                    value={overrideMoisture}
                    onChange={(e) => setOverrideMoisture(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white"
                  />
                  <button type="submit" className="px-3 py-2 rounded-lg bg-purple-700 text-white font-bold shrink-0 cursor-pointer">
                    Set Soil %
                  </button>
                </form>

                <div className="flex gap-2 items-center">
                  <input
                    type="number"
                    step="0.1"
                    placeholder="Test Rain mm (e.g. 30)"
                    value={testRainInput}
                    onChange={(e) => setTestRainInput(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white"
                  />
                  <button
                    type="button"
                    onClick={() => handleCheckRain(testRainInput)}
                    className="px-3 py-2 rounded-lg bg-sky-600 text-white font-bold shrink-0 cursor-pointer"
                  >
                    Test Rain
                  </button>
                  <input
                    type="number"
                    value={thresholdMm}
                    onChange={(e) => setThresholdMm(e.target.value)}
                    className="w-16 px-2 py-2 rounded-lg border border-slate-200 bg-white text-center font-bold"
                    title="Rain Threshold (mm)"
                  />
                  <button
                    type="button"
                    onClick={handleThresholdSave}
                    className="px-2.5 py-2 rounded-lg border border-slate-300 bg-white font-bold shrink-0 cursor-pointer"
                  >
                    Save Limit
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: Simple Rain Updates & Alerts */}
        {activeTab === 'history' && (
          <div className="space-y-3 text-xs">
            {events.length === 0 && notifications.length === 0 ? (
              <p className="text-slate-500 py-6 text-center font-medium">
                {isTamil ? 'இன்னும் கனமழை மாற்றங்கள் எதுவும் இல்லை.' : 'No heavy rain updates yet. Your original schedule is active.'}
              </p>
            ) : (
              <>
                {events.map((ev) => (
                  <div key={ev._id} className="p-3.5 rounded-xl bg-sky-50/70 border border-sky-200 space-y-1">
                    <div className="font-extrabold text-slate-900">
                      🌧️ {ev.event_date}: {ev.rainfall_mm} mm rain • Soil moisture {ev.soil_moisture_before_pct}% → {ev.soil_moisture_after_pct}%
                    </div>
                    {ev.irrigation_adjustments?.map((a, i) => (
                      <div key={i} className="text-emerald-900">💧 {isTamil ? a.reason_ta : a.reason}</div>
                    ))}
                    {ev.fertilizer_adjustments?.map((f, i) => (
                      <div key={i} className="text-amber-900">🧪 {isTamil ? f.reason_ta : f.reason}</div>
                    ))}
                  </div>
                ))}
                {notifications.slice(0, 6).map((n) => (
                  <div key={n._id} className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                    <span className="font-bold text-slate-900 block">🔔 {isTamil ? n.title_ta : n.title_en}</span>
                    <span className="text-slate-600">{isTamil ? n.message_ta : n.message_en}</span>
                  </div>
                ))}
                {versions.length > 1 && (
                  <div className="text-[11px] text-slate-500 font-semibold pt-1">
                    Schedule Versions Saved: {versions.map((v) => `v${v.version}`).join(' → ')}
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
