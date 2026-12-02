"""
Automatic & Idempotent Rainfall Monitoring Engine.
Evaluates daily accumulated rainfall against the configurable threshold (default 20 mm).
- Rainfall <= threshold_mm: keeps existing schedule unchanged.
- Rainfall > threshold_mm: prevents duplicate processing for the same (crop_id, event_date),
  updates Virtual IoT Soil Moisture via Water Balance Model, adjusts Irrigation & Fertilizer
  schedules, creates a new schedule version, logs the Rainfall Event, and sends Notifications.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
import uuid

from app.database import get_collection
from app.services.crop_schedule_engine import CropScheduleEngine, resolve_crop_template
from app.services.fertilizer_scheduler import FertilizerScheduler
from app.services.irrigation_scheduler import IrrigationScheduler
from app.services.notification_service import NotificationService
from app.services.virtual_sensor_engine import VirtualSensorEngine

DEFAULT_RAINFALL_THRESHOLD_MM = 20.0


class RainfallMonitor:
    EVENTS_COL = "rainfall_events"

    @classmethod
    def evaluate_rainfall_event(
        cls,
        tracker: Dict[str, Any],
        user_id: str,
        rainfall_mm: float,
        event_date: Optional[str] = None,
        source: str = "Open-Meteo Daily Accumulation",
        weather_temp_c: float = 28.0,
        weather_humidity_pct: float = 75.0,
        forecast_heavy_rain_mm: float = 0.0,
        threshold_mm: Optional[float] = None,
    ) -> Dict[str, Any]:
        crop_id = tracker["crop_id"]
        threshold = float(threshold_mm if threshold_mm is not None else tracker.get("rainfall_threshold_mm", DEFAULT_RAINFALL_THRESHOLD_MM))
        ev_date = event_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # 1. Check threshold: <= 20 mm keeps schedule unchanged
        if rainfall_mm <= threshold:
            # Update virtual sensor reading to reflect light/no rain without rescheduling
            sensor_reading = VirtualSensorEngine.simulate_and_store(
                crop_id=crop_id,
                user_id=user_id,
                soil_type=tracker.get("soil_type", "Red Sandy Loam"),
                growth_stage=tracker.get("current_stage", "Vegetative Growth"),
                crop_category=tracker.get("crop_category", "Field Crop"),
                weather_temp_c=weather_temp_c,
                weather_humidity_pct=weather_humidity_pct,
                rainfall_mm=rainfall_mm,
                source_note=f"Rainfall Monitor ({source})",
            )
            return {
                "triggered": False,
                "duplicate": False,
                "event_date": ev_date,
                "rainfall_mm": round(float(rainfall_mm), 1),
                "threshold_mm": threshold,
                "reason": f"Daily rainfall ({rainfall_mm:.1f} mm) did not exceed {threshold:.1f} mm threshold. Existing schedule preserved.",
                "sensor_reading": sensor_reading,
                "irrigation_adjustments": [],
                "fertilizer_adjustments": [],
            }

        # 2. Idempotency check: prevent duplicate processing for the same (crop_id, event_date)
        events_col = get_collection(cls.EVENTS_COL)
        existing_event = events_col.find_one({
            "crop_id": crop_id,
            "user_id": user_id,
            "event_date": ev_date,
        })
        if existing_event:
            return {
                "triggered": False,
                "duplicate": True,
                "event_date": ev_date,
                "rainfall_mm": round(float(rainfall_mm), 1),
                "threshold_mm": threshold,
                "reason": f"Rainfall event for {ev_date} already processed ({existing_event.get('_id')}). No duplicate adjustment made.",
                "existing_event": existing_event,
                "irrigation_adjustments": [],
                "fertilizer_adjustments": [],
            }

        # 3. Qualifying rainfall event (> threshold_mm) -> update Virtual IoT soil water balance
        event_id = f"rain_{uuid.uuid4().hex[:12]}"
        sensor_reading = VirtualSensorEngine.simulate_and_store(
            crop_id=crop_id,
            user_id=user_id,
            soil_type=tracker.get("soil_type", "Red Sandy Loam"),
            growth_stage=tracker.get("current_stage", "Vegetative Growth"),
            crop_category=tracker.get("crop_category", "Field Crop"),
            weather_temp_c=weather_temp_c,
            weather_humidity_pct=weather_humidity_pct,
            rainfall_mm=rainfall_mm,
            source_note=f"Qualifying Rainfall Event ({source})",
        )
        wb = sensor_reading["water_balance"]

        # 4. Load active schedule
        sched_col = get_collection(CropScheduleEngine.SCHEDULES_COL)
        sched_doc = sched_col.find_one({"crop_id": crop_id, "user_id": user_id})
        if not sched_doc:
            init = CropScheduleEngine.generate_initial_schedule(
                crop_id=crop_id,
                crop_name=tracker.get("crop_name", "Groundnut"),
                planting_date_str=tracker.get("planting_date", ev_date),
                total_days=tracker.get("total_days"),
            )
            CropScheduleEngine.save_schedule_version(
                crop_id=crop_id,
                user_id=user_id,
                version=1,
                tasks=init["tasks"],
                reason="Initial Crop Lifecycle Schedule",
            )
            sched_doc = sched_col.find_one({"crop_id": crop_id, "user_id": user_id})

        cur_version = int(sched_doc.get("current_version", 1))
        next_version = cur_version + 1
        tasks = sched_doc.get("tasks", [])

        # 5. Evaluate Irrigation Schedule
        irr_res = IrrigationScheduler.adjust_schedule(
            tasks=tasks,
            event_date_str=ev_date,
            rainfall_mm=rainfall_mm,
            water_balance=wb,
            rainfall_event_id=event_id,
            next_version=next_version,
            flow_rate_lpm=tracker.get("flow_rate_lpm"),
            acres=float(tracker.get("acres", 1.0)),
        )

        # 6. Evaluate Fertilizer Schedule
        fert_res = FertilizerScheduler.adjust_schedule(
            tasks=irr_res["tasks"],
            event_date_str=ev_date,
            rainfall_mm=rainfall_mm,
            water_balance=wb,
            rainfall_event_id=event_id,
            next_version=next_version,
            forecast_heavy_rain_mm=forecast_heavy_rain_mm,
        )

        updated_tasks = fert_res["tasks"]
        irr_adj = irr_res["adjustments"]
        fert_adj = fert_res["adjustments"]

        # 7. Save new schedule version only if any task was adjusted, or log review version
        CropScheduleEngine.save_schedule_version(
            crop_id=crop_id,
            user_id=user_id,
            version=next_version,
            tasks=updated_tasks,
            reason=f"Rainfall event {rainfall_mm:.1f} mm on {ev_date} (> {threshold:.1f} mm threshold)",
            rainfall_event_id=event_id,
        )

        # 8. Store Rainfall Event History
        event_doc = {
            "_id": event_id,
            "crop_id": crop_id,
            "user_id": user_id,
            "event_date": ev_date,
            "location": {
                "district": tracker.get("district"),
                "latitude": tracker.get("latitude"),
                "longitude": tracker.get("longitude"),
            },
            "rainfall_mm": round(float(rainfall_mm), 1),
            "threshold_mm": threshold,
            "source": source,
            "soil_moisture_before_pct": wb["moisture_before_pct"],
            "soil_moisture_after_pct": wb["moisture_after_pct"],
            "effective_rainfall_mm": wb["effective_rainfall_mm"],
            "irrigation_adjustments": irr_adj,
            "fertilizer_adjustments": fert_adj,
            "previous_version": cur_version,
            "new_version": next_version,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        events_col.insert_one(event_doc)

        # 9. Generate Farmer Notifications
        NotificationService.create_notification(
            user_id=user_id,
            crop_id=crop_id,
            notif_type="heavy_rainfall_detected",
            title_en=f"Heavy Rainfall Detected ({rainfall_mm:.1f} mm)",
            title_ta=f"கனமழை பதிவானது ({rainfall_mm:.1f} மி.மீ)",
            message_en=(
                f"{rainfall_mm:.1f} mm rain recorded on {ev_date} (above {threshold:.1f} mm threshold). "
                f"Estimated soil moisture updated from {wb['moisture_before_pct']}% to {wb['moisture_after_pct']}%."
            ),
            message_ta=(
                f"{ev_date} அன்று {rainfall_mm:.1f} மி.மீ மழை பதிவானது. மண் ஈரப்பதம் "
                f"{wb['moisture_before_pct']}%-லிருந்து {wb['moisture_after_pct']}% ஆக உயர்ந்துள்ளது."
            ),
            severity="warning",
            metadata={"event_id": event_id, "rainfall_mm": rainfall_mm},
        )

        for adj in irr_adj:
            if adj["action"] == "postponed":
                NotificationService.create_notification(
                    user_id=user_id,
                    crop_id=crop_id,
                    notif_type="irrigation_postponed",
                    title_en=f"Irrigation Postponed ({adj['previous_scheduled_date']} → {adj['revised_scheduled_date']})",
                    title_ta=f"பாசனம் ஒத்திவைக்கப்பட்டது ({adj['revised_scheduled_date']})",
                    message_en=adj["reason"],
                    message_ta=adj["reason_ta"],
                    severity="success",
                )
            else:
                NotificationService.create_notification(
                    user_id=user_id,
                    crop_id=crop_id,
                    notif_type="irrigation_required",
                    title_en=f"Irrigation Still Required on {adj['revised_scheduled_date']}",
                    title_ta=f"{adj['revised_scheduled_date']} அன்று பாசனம் தேவை",
                    message_en=adj["reason"],
                    message_ta=adj["reason_ta"],
                    severity="info",
                )

        for fadj in fert_adj:
            if fadj["action"] == "postponed":
                NotificationService.create_notification(
                    user_id=user_id,
                    crop_id=crop_id,
                    notif_type="fertilizer_postponed",
                    title_en=f"Fertilizer Postponed ({fadj['previous_scheduled_date']} → {fadj['revised_scheduled_date']})",
                    title_ta=f"உரமிடுதல் ஒத்திவைக்கப்பட்டது ({fadj['revised_scheduled_date']})",
                    message_en=fadj["reason"],
                    message_ta=fadj["reason_ta"],
                    severity="warning",
                )

        return {
            "triggered": True,
            "duplicate": False,
            "event": event_doc,
            "sensor_reading": sensor_reading,
            "irrigation_adjustments": irr_adj,
            "fertilizer_adjustments": fert_adj,
            "schedule_version": next_version,
        }

