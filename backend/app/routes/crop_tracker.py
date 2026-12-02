import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.database import get_collection
from app.services.auth_service import get_current_user_optional
from app.services.crop_schedule_engine import CropScheduleEngine, resolve_crop_template
from app.services.notification_service import NotificationService
from app.services.rainfall_monitor import DEFAULT_RAINFALL_THRESHOLD_MM, RainfallMonitor
from app.services.virtual_sensor_engine import VirtualSensorEngine
from app.services.weather_service import WeatherService

logger = logging.getLogger("agrisense.crop_tracker_routes")

router = APIRouter(prefix="/crop-tracker", tags=["Intelligent Crop Tracker & Virtual IoT"])


def _resolve_user_id(current_user: Optional[Dict[str, Any]]) -> str:
    if current_user and current_user.get("_id"):
        return str(current_user["_id"])
    return "farmer_demo_guest"


def _get_owned_tracker(crop_id: str, user_id: str) -> Dict[str, Any]:
    col = get_collection(CropScheduleEngine.TRACKERS_COL)
    tracker = col.find_one({"crop_id": crop_id, "user_id": user_id})
    if not tracker:
        raise HTTPException(status_code=404, detail="Crop tracker not found for this account.")
    return tracker


class StartTrackerRequest(BaseModel):
    crop_name: str
    district: str = "Thanjavur"
    state: str = "Tamil Nadu"
    country: str = "India"
    latitude: float = Field(10.7870, ge=-90.0, le=90.0)
    longitude: float = Field(79.1378, ge=-180.0, le=180.0)
    planting_date: Optional[str] = None
    soil_type: str = "Red Sandy Loam"
    acres: float = Field(1.0, gt=0.0, le=5000.0)
    total_days: Optional[int] = Field(None, ge=30, le=400)
    rainfall_threshold_mm: float = Field(DEFAULT_RAINFALL_THRESHOLD_MM, ge=5.0, le=150.0)
    flow_rate_lpm: Optional[float] = Field(None, gt=0.0)


class SensorOverrideRequest(BaseModel):
    soil_moisture_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    temperature_c: Optional[float] = Field(None, ge=-10.0, le=60.0)
    humidity_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    rainfall_mm: Optional[float] = Field(None, ge=0.0, le=500.0)
    soil_ph: Optional[float] = Field(None, ge=3.5, le=10.0)


class EvaluateRainfallRequest(BaseModel):
    rainfall_mm: Optional[float] = Field(None, ge=0.0, le=500.0)
    event_date: Optional[str] = None
    source: Optional[str] = None
    threshold_mm: Optional[float] = Field(None, ge=5.0, le=150.0)


class TrackerSettingsRequest(BaseModel):
    rainfall_threshold_mm: Optional[float] = Field(None, ge=5.0, le=150.0)
    flow_rate_lpm: Optional[float] = Field(None, gt=0.0)


@router.get("/list")
async def list_trackers(current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional)):
    user_id = _resolve_user_id(current_user)
    docs = list(get_collection(CropScheduleEngine.TRACKERS_COL).find({"user_id": user_id}).sort("created_at", -1))
    return {"trackers": docs}


@router.post("/{crop_id}/start")
async def start_crop_tracker(
    crop_id: str,
    req: StartTrackerRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    plant_date = req.planting_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")

    init = CropScheduleEngine.generate_initial_schedule(
        crop_id=crop_id,
        crop_name=req.crop_name,
        planting_date_str=plant_date,
        total_days=req.total_days,
        flow_rate_lpm=req.flow_rate_lpm,
    )
    tpl = init["template"]

    tracker_doc = {
        "_id": f"trk_{crop_id}_{user_id}",
        "crop_id": crop_id,
        "user_id": user_id,
        "crop_name": tpl["name"],
        "crop_name_ta": tpl["name_ta"],
        "crop_category": tpl["category"],
        "variety": tpl["variety"],
        "reference": tpl["reference"],
        "district": req.district,
        "state": req.state,
        "country": req.country,
        "latitude": req.latitude,
        "longitude": req.longitude,
        "planting_date": plant_date,
        "harvest_date": init["harvest_date"],
        "total_days": tpl["total_days"],
        "water_req_mm": tpl["water_req_mm"],
        "daily_water_mm": tpl["daily_water_mm"],
        "stages": tpl["stages"],
        "soil_type": req.soil_type,
        "acres": req.acres,
        "rainfall_threshold_mm": req.rainfall_threshold_mm,
        "flow_rate_lpm": req.flow_rate_lpm,
        "current_stage": tpl["stages"][0]["name"],
        "status": "active",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    trk_col = get_collection(CropScheduleEngine.TRACKERS_COL)
    existing = trk_col.find_one({"crop_id": crop_id, "user_id": user_id})
    if existing:
        trk_col.update_one({"crop_id": crop_id, "user_id": user_id}, {"$set": tracker_doc})
    else:
        trk_col.insert_one(tracker_doc)

    # Save Version 1 schedule
    CropScheduleEngine.save_schedule_version(
        crop_id=crop_id,
        user_id=user_id,
        version=1,
        tasks=init["tasks"],
        reason="Initial Crop Lifecycle Schedule",
    )

    # Initial Virtual IoT sensor reading
    sensor = VirtualSensorEngine.simulate_and_store(
        crop_id=crop_id,
        user_id=user_id,
        soil_type=req.soil_type,
        growth_stage=tpl["stages"][0]["name"],
        crop_category=tpl["category"],
        rainfall_mm=0.0,
        source_note="Initial Virtual IoT Baseline",
    )

    return {
        "tracker": tracker_doc,
        "schedule_version": 1,
        "tasks": init["tasks"],
        "sensor_reading": sensor,
    }


@router.get("/{crop_id}/schedule")
async def get_tracker_schedule(
    crop_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    tracker = _get_owned_tracker(crop_id, user_id)

    sched = get_collection(CropScheduleEngine.SCHEDULES_COL).find_one({"crop_id": crop_id, "user_id": user_id})
    tasks = sched.get("tasks", []) if sched else []
    version = sched.get("current_version", 1) if sched else 1

    # Compute current crop day & stage
    try:
        plant_dt = datetime.strptime(tracker["planting_date"], "%Y-%m-%d").date()
        today_dt = datetime.now(timezone.utc).date()
        current_day = max(1, min(tracker["total_days"], (today_dt - plant_dt).days + 1))
    except Exception:
        current_day = 1

    stages = tracker.get("stages", [])
    current_stage = next((s for s in stages if s["start_day"] <= current_day <= s["end_day"]), stages[0] if stages else {})
    latest_sensor = VirtualSensorEngine.get_latest_reading(crop_id, user_id)
    notifications = NotificationService.list_notifications(user_id, crop_id=crop_id, limit=20)
    events = list(get_collection(RainfallMonitor.EVENTS_COL).find({"crop_id": crop_id, "user_id": user_id}).sort("event_date", -1))

    return {
        "tracker": tracker,
        "current_day": current_day,
        "remaining_days": max(0, tracker["total_days"] - current_day),
        "current_stage": current_stage,
        "schedule_version": version,
        "tasks": tasks,
        "latest_sensor": latest_sensor,
        "notifications": notifications,
        "rainfall_events": events,
    }


@router.patch("/{crop_id}/task/{task_id}/complete")
async def mark_task_completed(
    crop_id: str,
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    _get_owned_tracker(crop_id, user_id)
    sched_col = get_collection(CropScheduleEngine.SCHEDULES_COL)
    sched = sched_col.find_one({"crop_id": crop_id, "user_id": user_id})
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")

    tasks = sched.get("tasks", [])
    found = False
    for t in tasks:
        if t.get("task_id") == task_id:
            t["status"] = "completed"
            t["completed_at"] = datetime.now(timezone.utc).isoformat()
            found = True
            break
    if not found:
        raise HTTPException(status_code=404, detail="Task not found.")

    sched_col.update_one(
        {"crop_id": crop_id, "user_id": user_id},
        {"$set": {"tasks": tasks, "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    return {"status": "completed", "task_id": task_id}


@router.get("/{crop_id}/sensors")
async def get_tracker_sensors(
    crop_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    _get_owned_tracker(crop_id, user_id)
    latest = VirtualSensorEngine.get_latest_reading(crop_id, user_id)
    history = VirtualSensorEngine.get_readings_history(crop_id, user_id, limit=25)
    return {"latest": latest, "history": history}


@router.post("/{crop_id}/sensor-override")
async def override_tracker_sensor(
    crop_id: str,
    req: SensorOverrideRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    _get_owned_tracker(crop_id, user_id)
    reading = VirtualSensorEngine.apply_manual_override(
        crop_id=crop_id,
        user_id=user_id,
        soil_moisture_pct=req.soil_moisture_pct,
        temperature_c=req.temperature_c,
        humidity_pct=req.humidity_pct,
        rainfall_mm=req.rainfall_mm,
        soil_ph=req.soil_ph,
    )
    return {"reading": reading}


@router.get("/{crop_id}/rainfall-events")
async def get_rainfall_events(
    crop_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    _get_owned_tracker(crop_id, user_id)
    events = list(get_collection(RainfallMonitor.EVENTS_COL).find({"crop_id": crop_id, "user_id": user_id}).sort("event_date", -1))
    return {"events": events}


@router.post("/{crop_id}/evaluate-rainfall")
async def evaluate_tracker_rainfall(
    crop_id: str,
    req: EvaluateRainfallRequest = EvaluateRainfallRequest(),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    tracker = _get_owned_tracker(crop_id, user_id)

    weather_warning = None
    forecast_heavy_mm = 0.0
    temp_c = 28.0
    humidity_pct = 75.0
    rainfall_mm = req.rainfall_mm
    ev_date = req.event_date
    source = req.source or "Open-Meteo Daily Accumulation"

    if rainfall_mm is None:
        # Fetch live Open-Meteo weather for the tracker's coordinates
        try:
            weather_data = await WeatherService.get_forecast_weather(
                latitude=float(tracker["latitude"]),
                longitude=float(tracker["longitude"]),
                crop_name=tracker.get("crop_name"),
                crop_daily_water_mm=float(tracker.get("daily_water_mm", 5.0)),
            )
            cur = weather_data.get("current", {})
            daily_0 = (weather_data.get("daily_7d") or [{}])[0]
            daily_next = (weather_data.get("daily_7d") or [])[1:3]
            rainfall_mm = float(daily_0.get("total_rainfall_mm") or cur.get("precipitation_mm") or 0.0)
            ev_date = ev_date or daily_0.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
            temp_c = float(cur.get("temperature_c") or 28.0)
            humidity_pct = float(cur.get("relative_humidity_pct") or 75.0)
            forecast_heavy_mm = max((float(d.get("total_rainfall_mm") or 0.0) for d in daily_next), default=0.0)

            if forecast_heavy_mm > (req.threshold_mm or tracker.get("rainfall_threshold_mm", DEFAULT_RAINFALL_THRESHOLD_MM)):
                NotificationService.create_notification(
                    user_id=user_id,
                    crop_id=crop_id,
                    notif_type="forecast_rainfall_warning",
                    title_en=f"Upcoming Heavy Rain Forecast ({forecast_heavy_mm:.1f} mm)",
                    title_ta=f"அடுத்த நாட்களில் கனமழை முன்னறிவிப்பு ({forecast_heavy_mm:.1f} மி.மீ)",
                    message_en=f"Open-Meteo forecasts up to {forecast_heavy_mm:.1f} mm rain in the next 48h. Plan field drainage & delay spraying.",
                    message_ta=f"அடுத்த 48 மணி நேரத்தில் {forecast_heavy_mm:.1f} மி.மீ மழை எதிர்பார்க்கப்படுகிறது. வடிகால் வசதியை சரிபார்க்கவும்.",
                    severity="info",
                )
        except Exception as e:
            logger.warning(f"[CropTracker] Weather API unavailable for {crop_id}: {e}")
            # Rule: Preserve last valid schedule and return weather data unavailable warning
            return {
                "triggered": False,
                "weather_unavailable": True,
                "warning": "Weather data is currently unavailable. Last valid crop schedule has been preserved.",
                "irrigation_adjustments": [],
                "fertilizer_adjustments": [],
            }

    result = RainfallMonitor.evaluate_rainfall_event(
        tracker=tracker,
        user_id=user_id,
        rainfall_mm=float(rainfall_mm),
        event_date=ev_date,
        source=source,
        weather_temp_c=temp_c,
        weather_humidity_pct=humidity_pct,
        forecast_heavy_rain_mm=forecast_heavy_mm,
        threshold_mm=req.threshold_mm,
    )
    return result


@router.get("/{crop_id}/schedule-history")
async def get_schedule_history(
    crop_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    _get_owned_tracker(crop_id, user_id)
    versions = list(get_collection(CropScheduleEngine.VERSIONS_COL).find({"crop_id": crop_id, "user_id": user_id}).sort("version", 1))
    return {"versions": versions}


@router.patch("/{crop_id}/settings")
async def update_tracker_settings(
    crop_id: str,
    req: TrackerSettingsRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
):
    user_id = _resolve_user_id(current_user)
    _get_owned_tracker(crop_id, user_id)
    updates: Dict[str, Any] = {}
    if req.rainfall_threshold_mm is not None:
        updates["rainfall_threshold_mm"] = float(req.rainfall_threshold_mm)
    if req.flow_rate_lpm is not None:
        updates["flow_rate_lpm"] = float(req.flow_rate_lpm)
    if updates:
        get_collection(CropScheduleEngine.TRACKERS_COL).update_one(
            {"crop_id": crop_id, "user_id": user_id},
            {"$set": updates},
        )
    return {"updated": updates}

