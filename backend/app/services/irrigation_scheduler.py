"""
Intelligent Rainfall-Based Irrigation Schedule Adjustment Engine.
Evaluates upcoming watering tasks after a qualifying rainfall event (> threshold mm).
Never blindly cancels all future irrigations; preserves completed and unaffected tasks.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional


class IrrigationScheduler:
    @classmethod
    def adjust_schedule(
        cls,
        tasks: List[Dict[str, Any]],
        event_date_str: str,
        rainfall_mm: float,
        water_balance: Dict[str, Any],
        rainfall_event_id: str,
        next_version: int,
        flow_rate_lpm: Optional[float] = None,
        acres: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Inspects future pending 'watering' tasks within 7 days of event_date_str.
        Returns updated tasks list and a list of affected irrigation adjustments.
        """
        event_dt = datetime.strptime(event_date_str, "%Y-%m-%d").date()
        moisture_before = water_balance["moisture_before_pct"]
        moisture_after = water_balance["moisture_after_pct"]
        optimal_min = water_balance["optimal_min_pct"]
        effective_rain = water_balance["effective_rainfall_mm"]
        is_sufficient = water_balance["is_sufficient_for_crop"]

        affected_adjustments: List[Dict[str, Any]] = []
        updated_tasks: List[Dict[str, Any]] = []

        for task in tasks:
            t = dict(task)
            # Never modify completed tasks or non-watering tasks
            if t.get("status") == "completed" or t.get("activity_type") != "watering":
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
            # Only evaluate upcoming irrigation tasks within [0, 7] days of rainfall event
            if not (0 <= days_away <= 7):
                updated_tasks.append(t)
                continue

            orig_water_mm = float(t.get("water_quantity_mm") or 35.0)
            orig_date_str = t.get("original_scheduled_date") or cur_date_str

            if is_sufficient and effective_rain >= orig_water_mm * 0.55:
                # Soil moisture is sufficient -> postpone irrigation by 2-4 days based on excess moisture
                excess_pct = max(0.0, moisture_after - optimal_min)
                shift_days = 4 if excess_pct >= 6.0 else (3 if excess_pct >= 3.0 else 2)
                revised_dt = cur_dt + timedelta(days=shift_days)
                revised_date_str = revised_dt.strftime("%Y-%m-%d")

                reason = (
                    f"Postponed {shift_days} days due to {rainfall_mm:.1f} mm rainfall "
                    f"(effective {effective_rain:.1f} mm). Soil moisture rose from "
                    f"{moisture_before:.1f}% to {moisture_after:.1f}% (sufficient >= {optimal_min:.1f}%)."
                )
                reason_ta = (
                    f"{rainfall_mm:.1f} மி.மீ மழையால் மண் ஈரப்பதம் {moisture_before:.1f}%-லிருந்து "
                    f"{moisture_after:.1f}% ஆக உயர்ந்ததால் பாசனம் {shift_days} நாட்கள் ஒத்திவைக்கப்பட்டது."
                )

                t["current_scheduled_date"] = revised_date_str
                t["status"] = "postponed"
                t["adjustment_reason"] = reason
                t["adjustment_reason_ta"] = reason_ta
                t["rainfall_event_id"] = rainfall_event_id
                t["schedule_version"] = next_version

                duration_min = None
                if flow_rate_lpm and flow_rate_lpm > 0:
                    liters = orig_water_mm * max(0.1, acres) * 4047.0
                    duration_min = round(liters / flow_rate_lpm, 1)

                affected_adjustments.append({
                    "task_id": t["task_id"],
                    "growth_stage": t.get("growth_stage"),
                    "action": "postponed",
                    "original_scheduled_date": orig_date_str,
                    "previous_scheduled_date": cur_date_str,
                    "revised_scheduled_date": revised_date_str,
                    "estimated_water_mm": orig_water_mm,
                    "irrigation_duration_min": duration_min,
                    "soil_moisture_before_pct": moisture_before,
                    "soil_moisture_after_pct": moisture_after,
                    "reason": reason,
                    "reason_ta": reason_ta,
                })
            else:
                # Soil moisture remains insufficient OR rainfall only partially met crop water requirement
                remaining_mm = round(max(10.0, orig_water_mm - effective_rain), 1) if effective_rain > 0 else orig_water_mm
                reason = (
                    f"Irrigation retained on {cur_date_str}: despite {rainfall_mm:.1f} mm rain "
                    f"(effective {effective_rain:.1f} mm), estimated soil moisture ({moisture_after:.1f}%) "
                    f"is below optimal ({optimal_min:.1f}%). Reduced water requirement to {remaining_mm} mm."
                )
                reason_ta = (
                    f"{rainfall_mm:.1f} மி.மீ மழை பெய்தும் மண் ஈரப்பதம் ({moisture_after:.1f}%) போதுமானதாக "
                    f"இல்லாததால் {cur_date_str} அன்று {remaining_mm} மி.மீ பாசனம் தேவை."
                )

                t["water_quantity_mm"] = remaining_mm
                t["status"] = "rescheduled" if remaining_mm != orig_water_mm else t.get("status", "pending")
                t["adjustment_reason"] = reason
                t["adjustment_reason_ta"] = reason_ta
                t["rainfall_event_id"] = rainfall_event_id
                t["schedule_version"] = next_version

                duration_min = None
                if flow_rate_lpm and flow_rate_lpm > 0:
                    liters = remaining_mm * max(0.1, acres) * 4047.0
                    duration_min = round(liters / flow_rate_lpm, 1)

                affected_adjustments.append({
                    "task_id": t["task_id"],
                    "growth_stage": t.get("growth_stage"),
                    "action": "retained_adjusted",
                    "original_scheduled_date": orig_date_str,
                    "previous_scheduled_date": cur_date_str,
                    "revised_scheduled_date": cur_date_str,
                    "estimated_water_mm": remaining_mm,
                    "irrigation_duration_min": duration_min,
                    "soil_moisture_before_pct": moisture_before,
                    "soil_moisture_after_pct": moisture_after,
                    "reason": reason,
                    "reason_ta": reason_ta,
                })

            updated_tasks.append(t)

        return {
            "tasks": updated_tasks,
            "adjustments": affected_adjustments,
        }

