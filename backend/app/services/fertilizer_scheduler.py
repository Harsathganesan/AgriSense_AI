"""
Intelligent Rainfall-Based Fertilizer Schedule Adjustment Engine.
Evaluates nutrient leaching & surface runoff risks when heavy rainfall (> threshold)
or forecast heavy rainfall occurs near scheduled fertilizer applications.
Never increases fertilizer quantity without justification and preserves completed tasks.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List


class FertilizerScheduler:
    @classmethod
    def adjust_schedule(
        cls,
        tasks: List[Dict[str, Any]],
        event_date_str: str,
        rainfall_mm: float,
        water_balance: Dict[str, Any],
        rainfall_event_id: str,
        next_version: int,
        forecast_heavy_rain_mm: float = 0.0,
    ) -> Dict[str, Any]:
        event_dt = datetime.strptime(event_date_str, "%Y-%m-%d").date()
        moisture_after = water_balance["moisture_after_pct"]
        field_capacity = water_balance["field_capacity_pct"]
        runoff_mm = water_balance["runoff_mm"]

        affected_adjustments: List[Dict[str, Any]] = []
        updated_tasks: List[Dict[str, Any]] = []

        for task in tasks:
            t = dict(task)
            if t.get("status") == "completed" or t.get("activity_type") != "fertilizer":
                updated_tasks.append(t)
                continue

            cur_date_str = t.get("current_scheduled_date")
            try:
                assert cur_date_str is not None
                cur_dt = datetime.strptime(cur_date_str, "%Y-%m-%d").date()
            except Exception:
                updated_tasks.append(t)
                continue

            days_away = (cur_dt - event_dt).days
            # Evaluate upcoming fertilizer tasks within [0, 3] days of the heavy rain event
            if not (0 <= days_away <= 3):
                updated_tasks.append(t)
                continue

            fert_type = (t.get("fertilizer_type") or t.get("description") or "").lower()
            is_foliar = "foliar" in fert_type or "spray" in fert_type or "wonder" in fert_type
            is_nitrogen = "urea" in fert_type or "nitrogen" in fert_type or "top dressing" in fert_type
            high_leaching_or_runoff = (
                rainfall_mm >= 25.0
                or runoff_mm >= 3.0
                or moisture_after >= (field_capacity - 2.0)
                or forecast_heavy_rain_mm >= 20.0
            )

            orig_date_str = t.get("original_scheduled_date") or cur_date_str

            if (is_foliar or is_nitrogen) and high_leaching_or_runoff:
                shift_days = 3 if rainfall_mm >= 35.0 or forecast_heavy_rain_mm >= 25.0 else 2
                revised_dt = cur_dt + timedelta(days=shift_days)
                revised_date_str = revised_dt.strftime("%Y-%m-%d")

                risk_type = "foliar wash-off" if is_foliar else "nitrogen leaching & surface runoff"
                reason = (
                    f"Postponed {shift_days} days to prevent {risk_type} after {rainfall_mm:.1f} mm rain "
                    f"(soil moisture {moisture_after:.1f}% near field capacity {field_capacity:.1f}%). "
                    f"Original dosage preserved."
                )
                reason_ta = (
                    f"{rainfall_mm:.1f} மி.மீ கனமழையால் உரம் அடித்துச் செல்லப்படுவதைத் தடுக்க "
                    f"உரமிடுதல் {shift_days} நாட்கள் ஒத்திவைக்கப்பட்டது. அளவு மாற்றப்படவில்லை."
                )

                t["current_scheduled_date"] = revised_date_str
                t["status"] = "postponed"
                t["adjustment_reason"] = reason
                t["adjustment_reason_ta"] = reason_ta
                t["rainfall_event_id"] = rainfall_event_id
                t["schedule_version"] = next_version

                affected_adjustments.append({
                    "task_id": t["task_id"],
                    "fertilizer_type": t.get("fertilizer_type") or t.get("growth_stage"),
                    "quantity": t.get("fertilizer_quantity") or t.get("description"),
                    "action": "postponed",
                    "original_scheduled_date": orig_date_str,
                    "previous_scheduled_date": cur_date_str,
                    "revised_scheduled_date": revised_date_str,
                    "reason": reason,
                    "reason_ta": reason_ta,
                })
            else:
                reason = (
                    f"Retained on {cur_date_str}: {rainfall_mm:.1f} mm rainfall does not pose "
                    f"excessive leaching risk for this application at {moisture_after:.1f}% soil moisture."
                )
                reason_ta = (
                    f"{rainfall_mm:.1f} மி.மீ மழைக்குப் பிறகும் உரம் இடுவதற்கு உகந்த சூழல் உள்ளதால் "
                    f"{cur_date_str} தேதி மாற்றப்படவில்லை."
                )
                affected_adjustments.append({
                    "task_id": t["task_id"],
                    "fertilizer_type": t.get("fertilizer_type") or t.get("growth_stage"),
                    "quantity": t.get("fertilizer_quantity") or t.get("description"),
                    "action": "retained",
                    "original_scheduled_date": orig_date_str,
                    "previous_scheduled_date": cur_date_str,
                    "revised_scheduled_date": cur_date_str,
                    "reason": reason,
                    "reason_ta": reason_ta,
                })

            updated_tasks.append(t)

        return {
            "tasks": updated_tasks,
            "adjustments": affected_adjustments,
        }

