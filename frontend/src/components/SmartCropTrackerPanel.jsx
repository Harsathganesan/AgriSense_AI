import React, { useState, useEffect } from 'react';
import {
  Cpu,
  CloudRain,
  Droplets,
  Thermometer,
  FlaskConical,
  CheckCircle2,
  Clock,
  Bell,
  History,
  Sliders,
  RefreshCw,
  AlertTriangle,
  Calendar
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

  const [taskFilter, setTaskFilter] = useState('all'); // all, watering, fertilizer, maintenance, completed, postponed, rescheduled
  const [activeSubTab, setActiveSubTab] = useState('schedule'); // schedule, events, versions, notifications

  // Configurable threshold & manual test override
  const [thresholdMm, setThresholdMm] = useState(20);
  const [showOverride, setShowOverride] = useState(false);
  const [overrideMoisture, setOverrideMoisture] = useState('');
  const [overrideRain, setOverrideRain] = useState('');
  const [testRainInput, setTestRainInput] = useState('');

  const initOrLoadTracker = async () => {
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
      } catch (notFoundErr) {
        // Auto-start tracker in backend if not started yet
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
      setError(err.response?.data?.detail || 'Could not load smart crop tracker.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    initOrLoadTracker();
  }, [cropId, cropName, district]);

  const handleEvaluateRainfall = async (customRainMm = null) => {
    try {
      setEvaluating(true);
      setError('');
      setStatusMsg('');
      const payload = {};
      if (customRainMm !== null && customRainMm !== '' && !isNaN(Number(customRainMm))) {
        payload.rainfall_mm = Number(customRainMm);
        payload.source = 'Manual Rainfall Test';
      }
      const res = await cropTrackerApi.evaluateRainfall(cropId, payload);
      if (res.data?.weather_unavailable) {
        setError(res.data.warning);
      } else if (res.data?.triggered) {
        setStatusMsg(
          isTamil
            ? `கனமழை (${res.data.event?.rainfall_mm} மி.மீ) கண்டறியப்பட்டு அட்டவணை புதுப்பிக்கப்பட்டது (v${res.data.schedule_version}).`
            : `Heavy rainfall (${res.data.event?.rainfall_mm} mm) processed. Schedule updated to v${res.data.schedule_version}.`
        );
      } else {
        setStatusMsg(res.data?.reason || 'Rainfall evaluated. Schedule unchanged.');
      }
      await initOrLoadTracker();
    } catch (err) {
      setError(err.response?.data?.detail || 'Rainfall evaluation failed.');
    } finally {
      setEvaluating(false);
    }
  };

  const handleSensorOverride = async (e) => {
    e.preventDefault();
    try {
      setEvaluating(true);
      setError('');
      const payload = {};
      if (overrideMoisture !== '') payload.soil_moisture_pct = Number(overrideMoisture);
      if (overrideRain !== '') payload.rainfall_mm = Number(overrideRain);
      await cropTrackerApi.sensorOverride(cropId, payload);
      setStatusMsg(isTamil ? 'Virtual IoT சென்சார் மதிப்பு மாற்றப்பட்டது.' : 'Virtual IoT sensor override saved.');
      setShowOverride(false);
      await initOrLoadTracker();
    } catch (err) {
      setError(err.response?.data?.detail || 'Sensor override failed.');
    } finally {
      setEvaluating(false);
    }
  };

  const handleThresholdUpdate = async () => {
    try {
      await cropTrackerApi.updateSettings(cropId, { rainfall_threshold_mm: Number(thresholdMm) });
      setStatusMsg(
        isTamil
          ? `மழை எச்சரிக்கை வரம்பு ${thresholdMm} மி.மீ ஆக மாற்றப்பட்டது.`
          : `Rainfall threshold updated to ${thresholdMm} mm.`
      );
      await initOrLoadTracker();
    } catch (err) {
      setError('Failed to update threshold.');
    }
  };

  const handleCompleteTask = async (taskId) => {
    try {
      await cropTrackerApi.completeTask(cropId, taskId);
      await initOrLoadTracker();
    } catch (err) {
      setError('Could not mark task complete.');
    }
  };

  const tracker = trackerData?.tracker || {};
  const tasks = trackerData?.tasks || [];
  const sensor = trackerData?.latest_sensor || {};
  const events = trackerData?.rainfall_events || [];
  const notifications = trackerData?.notifications || [];

  const nextIrrigation = tasks.find((t) => t.activity_type === 'watering' && t.status !== 'completed');
  const nextFertilizer = tasks.find((t) => t.activity_type === 'fertilizer' && t.status !== 'completed');

  const filteredTasks = tasks.filter((t) => {
    if (taskFilter === 'all') return true;
    if (['watering', 'fertilizer'].includes(taskFilter)) return t.activity_type === taskFilter;
    if (taskFilter === 'maintenance') return ['maintenance', 'weed_management', 'harvest'].includes(t.activity_type);
    return t.status === taskFilter;
  });

  return (
    <div className="space-y-4 sm:space-y-5">
      {/* 1. Virtual IoT Sensor Panel & Rainfall Monitor Controls */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-purple-50 text-purple-700 border border-purple-200 flex items-center justify-center shrink-0">
              <Cpu className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-sm sm:text-base font-extrabold text-slate-900">
                  {isTamil ? 'மெய்நிகர் IoT சென்சார்கள் & மழை கண்காணிப்பு' : 'Virtual IoT Sensors & Rainfall Monitor'}
                </h3>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-purple-100 text-purple-800 border border-purple-200">
                  {sensor.simulation_label || 'Virtual / Simulated'}
                </span>
              </div>
              <span className="text-[11px] text-slate-500 font-medium block mt-0.5">
                {isTamil ? 'பயிர் விதைப்பு தேதி:' : 'Planted:'} {tracker.planting_date || '--'} •{' '}
                {isTamil ? 'அறுவடை:' : 'Est. Harvest:'} {tracker.harvest_date || '--'} •{' '}
                v{trackerData?.schedule_version || 1}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <button
              type="button"
              onClick={() => handleEvaluateRainfall(null)}
              disabled={evaluating || loading}
              className="px-3 py-1.5 rounded-xl bg-[#238636] hover:bg-emerald-700 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${evaluating ? 'animate-spin' : ''}`} />
              <span>{isTamil ? 'நேரலை மழை சரிபார்' : 'Check Live Rainfall'}</span>
            </button>
            <button
              type="button"
              onClick={() => setShowOverride(!showOverride)}
              className="px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-bold flex items-center gap-1 cursor-pointer"
            >
              <Sliders className="w-3.5 h-3.5" />
              <span>{isTamil ? 'சென்சார் சோதனை' : 'Test / Override'}</span>
            </button>
          </div>
        </div>

        {/* 5 Virtual IoT Sensor Cards + Next Dates */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
          <div className="p-3 rounded-xl bg-teal-50/70 border border-teal-200">
            <span className="text-[10px] font-bold text-teal-800 uppercase block">Soil Moisture (Sim)</span>
            <span className="text-lg font-black text-slate-900 mt-0.5 block">{sensor.soil_moisture_pct ?? '--'}%</span>
          </div>
          <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200">
            <span className="text-[10px] font-bold text-amber-800 uppercase block">Temp (Sim)</span>
            <span className="text-lg font-black text-slate-900 mt-0.5 block">{sensor.temperature_c ?? '--'}°C</span>
          </div>
          <div className="p-3 rounded-xl bg-sky-50/70 border border-sky-200">
            <span className="text-[10px] font-bold text-sky-800 uppercase block">Humidity (Sim)</span>
            <span className="text-lg font-black text-slate-900 mt-0.5 block">{sensor.humidity_pct ?? '--'}%</span>
          </div>
          <div className="p-3 rounded-xl bg-indigo-50/70 border border-indigo-200">
            <span className="text-[10px] font-bold text-indigo-800 uppercase block">Rainfall (Sim)</span>
            <span className="text-lg font-black text-slate-900 mt-0.5 block">{sensor.rainfall_mm ?? 0} mm</span>
          </div>
          <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200">
            <span className="text-[10px] font-bold text-emerald-800 uppercase block">Soil pH (Sim)</span>
            <span className="text-lg font-black text-slate-900 mt-0.5 block">{sensor.soil_ph ?? '6.6'}</span>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
            <span className="text-[10px] font-bold text-slate-500 uppercase block">Next Water / Fert</span>
            <span className="text-xs font-extrabold text-slate-900 mt-1 block truncate">
              💧 {nextIrrigation?.current_scheduled_date || '--'}
            </span>
            <span className="text-xs font-extrabold text-emerald-700 block truncate">
              🧪 {nextFertilizer?.current_scheduled_date || '--'}
            </span>
          </div>
        </div>

        {/* Manual Test / Threshold Panel */}
        {showOverride && (
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <form onSubmit={handleSensorOverride} className="space-y-2">
              <span className="font-extrabold text-slate-800 block">Manual Virtual Sensor Override</span>
              <div className="flex gap-2">
                <input
                  type="number"
                  step="0.1"
                  placeholder="Soil Moisture %"
                  value={overrideMoisture}
                  onChange={(e) => setOverrideMoisture(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
                />
                <input
                  type="number"
                  step="0.1"
                  placeholder="Rainfall mm"
                  value={overrideRain}
                  onChange={(e) => setOverrideRain(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
                />
                <button type="submit" className="px-3 py-1.5 rounded-lg bg-purple-700 text-white font-bold shrink-0 cursor-pointer">
                  Save
                </button>
              </div>
            </form>

            <div className="space-y-2">
              <span className="font-extrabold text-slate-800 block">Threshold (mm) & Simulate Rainfall Event</span>
              <div className="flex gap-2">
                <input
                  type="number"
                  value={thresholdMm}
                  onChange={(e) => setThresholdMm(e.target.value)}
                  className="w-20 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white font-bold"
                />
                <button type="button" onClick={handleThresholdUpdate} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white font-bold cursor-pointer">
                  Set
                </button>
                <input
                  type="number"
                  step="0.1"
                  placeholder="Test Rain mm (e.g. 28)"
                  value={testRainInput}
                  onChange={(e) => setTestRainInput(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
                />
                <button
                  type="button"
                  onClick={() => handleEvaluateRainfall(testRainInput)}
                  className="px-3 py-1.5 rounded-lg bg-sky-600 text-white font-bold shrink-0 cursor-pointer"
                >
                  Run
                </button>
              </div>
            </div>
          </div>
        )}

        {statusMsg && (
          <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-bold text-emerald-900">
            {statusMsg}
          </div>
        )}
        {error && (
          <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-bold text-rose-700">
            {error}
          </div>
        )}
      </div>

      {/* 2. Dynamic Lifecycle Schedule, Rainfall History, Versions & Notifications */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl text-xs font-bold overflow-x-auto">
            {[
              { id: 'schedule', label: isTamil ? `முழு அட்டவணை (${tasks.length})` : `Full Schedule (${tasks.length})` },
              { id: 'events', label: isTamil ? `மழை நிகழ்வுகள் (${events.length})` : `Rainfall Events (${events.length})` },
              { id: 'versions', label: isTamil ? `பதிப்புகள் (${versions.length})` : `Versions (${versions.length})` },
              { id: 'notifications', label: isTamil ? `அறிவிப்புகள் (${notifications.length})` : `Alerts (${notifications.length})` }
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveSubTab(tab.id)}
                className={`px-3 py-1.5 rounded-lg whitespace-nowrap transition cursor-pointer ${
                  activeSubTab === tab.id ? 'bg-white text-[#238636] shadow-2xs' : 'text-slate-600'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {activeSubTab === 'schedule' && (
            <div className="flex items-center gap-1 flex-wrap text-[11px] font-bold">
              {['all', 'watering', 'fertilizer', 'maintenance', 'completed', 'postponed', 'rescheduled'].map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setTaskFilter(f)}
                  className={`px-2.5 py-1 rounded-lg border capitalize cursor-pointer ${
                    taskFilter === f
                      ? 'bg-[#238636] text-white border-[#238636]'
                      : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Sub-tab 1: Full Schedule */}
        {activeSubTab === 'schedule' && (
          <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
            {filteredTasks.map((t) => {
              const isChanged = t.original_scheduled_date !== t.current_scheduled_date || t.status === 'postponed' || t.status === 'rescheduled';
              return (
                <div
                  key={t.task_id}
                  className={`p-3 rounded-xl border text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 ${
                    t.status === 'completed'
                      ? 'bg-emerald-50/50 border-emerald-200 opacity-80'
                      : t.status === 'postponed'
                      ? 'bg-amber-50/70 border-amber-200'
                      : 'bg-slate-50/70 border-slate-200'
                  }`}
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono font-extrabold text-slate-700 bg-white px-2 py-0.5 rounded border border-slate-200">
                        Day {t.day_number} • {t.current_scheduled_date}
                      </span>
                      {isChanged && (
                        <span className="text-[10px] font-mono line-through text-slate-400">
                          Orig: {t.original_scheduled_date}
                        </span>
                      )}
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-white border border-slate-200 text-slate-700">
                        {t.activity_type}
                      </span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        t.status === 'completed'
                          ? 'bg-emerald-100 text-emerald-800'
                          : t.status === 'postponed'
                          ? 'bg-amber-100 text-amber-800'
                          : t.status === 'rescheduled'
                          ? 'bg-sky-100 text-sky-800'
                          : 'bg-slate-200 text-slate-700'
                      }`}>
                        {t.status}
                      </span>
                    </div>
                    <p className="font-bold text-slate-900">
                      {isTamil && t.description_ta ? t.description_ta : t.description}
                      {t.water_quantity_mm ? ` (${t.water_quantity_mm} mm)` : ''}
                    </p>
                    <span className="text-[11px] text-slate-500 block">Stage: {t.growth_stage}</span>
                    {t.adjustment_reason && (
                      <p className="text-[11px] text-amber-900 bg-amber-100/60 px-2.5 py-1 rounded-lg font-medium">
                        {isTamil && t.adjustment_reason_ta ? t.adjustment_reason_ta : t.adjustment_reason}
                      </p>
                    )}
                  </div>

                  {t.status !== 'completed' && (
                    <button
                      type="button"
                      onClick={() => handleCompleteTask(t.task_id)}
                      className="self-start sm:self-center px-3 py-1.5 rounded-lg bg-white border border-emerald-300 text-emerald-800 hover:bg-emerald-50 font-bold shrink-0 cursor-pointer flex items-center gap-1"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>{isTamil ? 'முடிந்தது' : 'Mark Done'}</span>
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {/* Sub-tab 2: Rainfall Events */}
        {activeSubTab === 'events' && (
          <div className="space-y-2.5 text-xs">
            {events.length === 0 ? (
              <p className="text-slate-500 py-4 text-center font-medium">
                {isTamil ? '20 மி.மீ-க்கு மேல் மழை நிகழ்வுகள் இன்னும் பதிவாகவில்லை.' : 'No qualifying rainfall events (> threshold) recorded yet.'}
              </p>
            ) : (
              events.map((ev) => (
                <div key={ev._id} className="p-3.5 rounded-xl bg-sky-50/60 border border-sky-200 space-y-1.5">
                  <div className="flex items-center justify-between font-extrabold text-slate-900">
                    <span>🌧️ {ev.event_date} — {ev.rainfall_mm} mm ({ev.source})</span>
                    <span className="text-sky-800">v{ev.previous_version} → v{ev.new_version}</span>
                  </div>
                  <div className="text-[11px] text-slate-700 font-semibold">
                    Soil Moisture: {ev.soil_moisture_before_pct}% → {ev.soil_moisture_after_pct}% • Effective Rain: {ev.effective_rainfall_mm} mm
                  </div>
                  {ev.irrigation_adjustments?.map((a, i) => (
                    <div key={i} className="text-[11px] text-emerald-900 bg-white/80 p-2 rounded-lg border border-emerald-100">
                      💧 {a.reason}
                    </div>
                  ))}
                  {ev.fertilizer_adjustments?.map((f, i) => (
                    <div key={i} className="text-[11px] text-amber-900 bg-white/80 p-2 rounded-lg border border-amber-100">
                      🧪 {f.reason}
                    </div>
                  ))}
                </div>
              ))
            )}
          </div>
        )}

        {/* Sub-tab 3: Schedule Versions */}
        {activeSubTab === 'versions' && (
          <div className="space-y-2.5 text-xs">
            {versions.map((v) => (
              <div key={v._id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between">
                <div>
                  <span className="font-extrabold text-slate-900 block">
                    Version {v.version} {v.version === 1 ? '(Original Schedule)' : '(Revised Schedule)'}
                  </span>
                  <span className="text-[11px] text-slate-600">{v.reason}</span>
                </div>
                <span className="text-[11px] font-mono text-slate-500">{v.tasks?.length || 0} tasks</span>
              </div>
            ))}
          </div>
        )}

        {/* Sub-tab 4: Notifications */}
        {activeSubTab === 'notifications' && (
          <div className="space-y-2 text-xs">
            {notifications.length === 0 ? (
              <p className="text-slate-500 py-4 text-center font-medium">No notifications yet.</p>
            ) : (
              notifications.map((n) => (
                <div key={n._id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <span className="font-extrabold text-slate-900 block">
                    🔔 {isTamil ? n.title_ta : n.title_en}
                  </span>
                  <p className="text-slate-600">{isTamil ? n.message_ta : n.message_en}</p>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}

