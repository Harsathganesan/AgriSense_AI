"""
Dynamic Crop Lifecycle Schedule Engine & Versioning Manager.
Generates crop-specific schedules (not one fixed 100-day schedule) from ICAR / TNAU
references, persists tasks in MongoDB, and manages versioned schedule regeneration.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import uuid

from app.database import get_collection

CROP_LIFECYCLE_CATALOG: Dict[str, Dict[str, Any]] = {
    "paddy": {
        "crop_key": "paddy",
        "name": "Paddy / Rice",
        "name_ta": "நெல்",
        "variety": "ADT 43 / CR 1009 / ASD 16",
        "category": "Cereal",
        "total_days": 120,
        "water_req_mm": 1100,
        "daily_water_mm": 6.5,
        "reference": "TNAU & ICAR Rice Agronomy Guide (Default)",
        "stages": [
            {"id": 1, "name": "Transplanting & Anchor", "name_ta": "நடவு மற்றும் வேர் பிடித்தல்", "start_day": 1, "end_day": 20},
            {"id": 2, "name": "Active Tillering", "name_ta": "தூர்கட்டும் பருவம்", "start_day": 21, "end_day": 45},
            {"id": 3, "name": "Panicle Initiation", "name_ta": "கதிர் உருவாகும் பருவம்", "start_day": 46, "end_day": 75},
            {"id": 4, "name": "Grain Filling", "name_ta": "பால் பிடிக்கும் பருவம்", "start_day": 76, "end_day": 100},
            {"id": 5, "name": "Maturation & Harvest", "name_ta": "முதிர்ச்சி மற்றும் அறுவடை", "start_day": 101, "end_day": 120},
        ],
        "irrigations": [
            {"day": 1, "water_mm": 50.0, "desc": "Transplanting saturation irrigation", "desc_ta": "நடவு நீர் பாய்ச்சுதல்"},
            {"day": 10, "water_mm": 40.0, "desc": "Seedling establishment irrigation", "desc_ta": "உயிர் தண்ணீர்"},
            {"day": 25, "water_mm": 45.0, "desc": "Active tillering irrigation", "desc_ta": "தூர்கட்டும் பருவ நீர்"},
            {"day": 38, "water_mm": 45.0, "desc": "Mid-tillering irrigation", "desc_ta": "இடை தூர்கட்டும் நீர்"},
            {"day": 50, "water_mm": 50.0, "desc": "Panicle initiation critical irrigation", "desc_ta": "கதிர் உருவாகும் பருவ நீர்"},
            {"day": 65, "water_mm": 50.0, "desc": "Booting & heading irrigation", "desc_ta": "பூக்கும் பருவ நீர்"},
            {"day": 82, "water_mm": 45.0, "desc": "Milking & grain filling irrigation", "desc_ta": "பால் பிடிக்கும் பருவ நீர்"},
            {"day": 98, "water_mm": 35.0, "desc": "Final dough-stage irrigation before drainage", "desc_ta": "இறுதிப் பாசனம்"},
        ],
        "fertilizers": [
            {"day": 1, "type": "Basal FYM + DAP + Potash + Zinc", "qty": "10 t FYM + 50 kg DAP + 20 kg MOP + 10 kg ZnSO4 / acre"},
            {"day": 25, "type": "Top Dressing 1 (Urea + Potash)", "qty": "35 kg Urea + 15 kg MOP / acre"},
            {"day": 50, "type": "Panicle Booster (Urea + Potash)", "qty": "25 kg Urea + 15 kg MOP / acre"},
        ],
        "weeds_and_maintenance": [
            {"day": 3, "type": "weed_management", "desc": "Pre-emergence herbicide (Butachlor / Pretilachlor) application"},
            {"day": 22, "type": "weed_management", "desc": "Cono-weeder / hand weeding at active tillering"},
            {"day": 42, "type": "maintenance", "desc": "Pest & stem borer scouting; install pheromone traps"},
            {"day": 70, "type": "maintenance", "desc": "Leaf folder & blast disease inspection"},
            {"day": 120, "type": "harvest", "desc": "Drain field 10 days prior; harvest at 80% golden grain maturity"},
        ],
    },
    "groundnut": {
        "crop_key": "groundnut",
        "name": "Groundnut",
        "name_ta": "நிலக்கடலை",
        "variety": "VRI 2 / TMV 7 / Dharani",
        "category": "Oilseed",
        "total_days": 105,
        "water_req_mm": 450,
        "daily_water_mm": 4.5,
        "reference": "TNAU & ICAR Groundnut Package of Practices (Default)",
        "stages": [
            {"id": 1, "name": "Sowing & Germination", "name_ta": "விதைப்பு மற்றும் முளைப்பு", "start_day": 1, "end_day": 10},
            {"id": 2, "name": "Vegetative Growth", "name_ta": "செடி வளர்ச்சிப் பருவம்", "start_day": 11, "end_day": 35},
            {"id": 3, "name": "Flowering & Pegging", "name_ta": "பூக்கும் மற்றும் விழுது பாய்தல்", "start_day": 36, "end_day": 60},
            {"id": 4, "name": "Pod Formation & Filling", "name_ta": "காய் பிடிக்கும் பருவம்", "start_day": 61, "end_day": 85},
            {"id": 5, "name": "Maturation & Harvest", "name_ta": "முதிர்ச்சி மற்றும் அறுவடை", "start_day": 86, "end_day": 105},
        ],
        "irrigations": [
            {"day": 1, "water_mm": 35.0, "desc": "Sowing irrigation", "desc_ta": "விதைப்பு நீர்"},
            {"day": 5, "water_mm": 30.0, "desc": "Life irrigation", "desc_ta": "உயிர் தண்ணீர்"},
            {"day": 20, "water_mm": 35.0, "desc": "Vegetative growth irrigation", "desc_ta": "வளர்ச்சிப் பருவ நீர்"},
            {"day": 38, "water_mm": 40.0, "desc": "Flowering stage irrigation", "desc_ta": "பூக்கும் பருவ நீர்"},
            {"day": 52, "water_mm": 40.0, "desc": "Peg penetration irrigation", "desc_ta": "விழுது பாயும் நீர்"},
            {"day": 70, "water_mm": 40.0, "desc": "Pod filling irrigation", "desc_ta": "காய் வளர்ச்சி நீர்"},
            {"day": 88, "water_mm": 30.0, "desc": "Maturation irrigation", "desc_ta": "முதிர்ச்சிப் பருவ நீர்"},
        ],
        "fertilizers": [
            {"day": 1, "type": "Basal FYM + DAP + MOP + Neem Cake", "qty": "5 t FYM + 40 kg DAP + 25 kg MOP + 100 kg Neem Cake / acre"},
            {"day": 25, "type": "Top Dressing (Urea + Gypsum)", "qty": "20 kg Urea + 80 kg Gypsum / acre"},
            {"day": 45, "type": "Foliar Flower Booster + Borax", "qty": "2 kg Groundnut Wonder + 200 g Borax foliar spray / acre"},
            {"day": 65, "type": "Pod Hardening Potash Foliar", "qty": "2 kg MOP foliar spray in 200 L water / acre"},
        ],
        "weeds_and_maintenance": [
            {"day": 2, "type": "weed_management", "desc": "Pre-emergence Pendimethalin spray"},
            {"day": 20, "type": "weed_management", "desc": "Hand weeding & earthing up before pegging"},
            {"day": 42, "type": "maintenance", "desc": "Earthing up for smooth peg penetration"},
            {"day": 75, "type": "maintenance", "desc": "Tikka leaf spot & spodoptera scouting"},
            {"day": 105, "type": "harvest", "desc": "Harvest when inner shell turns dark & kernels plump"},
        ],
    },
    "blackgram": {
        "crop_key": "blackgram",
        "name": "Black Gram",
        "name_ta": "உளுந்து",
        "variety": "VBN 6 / VBN 8 / CO 6",
        "category": "Pulse",
        "total_days": 70,
        "water_req_mm": 300,
        "daily_water_mm": 4.0,
        "reference": "TNAU Pulse Agronomy Standards (Default)",
        "stages": [
            {"id": 1, "name": "Germination & Seedling", "name_ta": "முளைப்பு மற்றும் நாற்று", "start_day": 1, "end_day": 12},
            {"id": 2, "name": "Vegetative Branching", "name_ta": "கிளைக்கும் பருவம்", "start_day": 13, "end_day": 28},
            {"id": 3, "name": "Flowering & Pod Setting", "name_ta": "பூக்கும் மற்றும் காய் பிடிக்கும் பருவம்", "start_day": 29, "end_day": 50},
            {"id": 4, "name": "Pod Maturity & Harvest", "name_ta": "முதிர்ச்சி மற்றும் அறுவடை", "start_day": 51, "end_day": 70},
        ],
        "irrigations": [
            {"day": 1, "water_mm": 30.0, "desc": "Sowing irrigation", "desc_ta": "விதைப்பு நீர்"},
            {"day": 5, "water_mm": 25.0, "desc": "Life irrigation", "desc_ta": "உயிர் தண்ணீர்"},
            {"day": 22, "water_mm": 30.0, "desc": "Branching irrigation", "desc_ta": "கிளைக்கும் பருவ நீர்"},
            {"day": 40, "water_mm": 35.0, "desc": "Pod setting irrigation", "desc_ta": "காய் பிடிக்கும் நீர்"},
        ],
        "fertilizers": [
            {"day": 1, "type": "Basal FYM + DAP + Potash", "qty": "5 t FYM + 25 kg DAP + 12 kg MOP / acre"},
            {"day": 30, "type": "TNAU Pulse Wonder Foliar Spray", "qty": "2 kg Pulse Wonder foliar spray in 200 L water / acre"},
        ],
        "weeds_and_maintenance": [
            {"day": 18, "type": "weed_management", "desc": "First hand weeding before canopy closure"},
            {"day": 35, "type": "maintenance", "desc": "Yellow mosaic virus & whitefly sticky trap check"},
            {"day": 70, "type": "harvest", "desc": "Harvest when 80% pods turn black"},
        ],
    },
}


def resolve_crop_template(crop_name: str, custom_days: Optional[int] = None) -> Dict[str, Any]:
    name_l = (crop_name or "").lower()
    if "paddy" in name_l or "rice" in name_l or "நெல்" in name_l:
        tpl = dict(CROP_LIFECYCLE_CATALOG["paddy"])
    elif "groundnut" in name_l or "peanut" in name_l or "நிலக்கடலை" in name_l:
        tpl = dict(CROP_LIFECYCLE_CATALOG["groundnut"])
    elif "black" in name_l or "urad" in name_l or "gram" in name_l or "உளுந்து" in name_l:
        tpl = dict(CROP_LIFECYCLE_CATALOG["blackgram"])
    else:
        # pyrefly: ignore[unnecessary-type-conversion]
        total_days = int(custom_days or (150 if "cotton" in name_l else (95 if "millet" in name_l or "ragi" in name_l else 100)))
        tpl = {
            "crop_key": name_l.replace(" ", "_") or "field_crop",
            "name": crop_name or "Field Crop",
            "name_ta": crop_name or "பயிர்",
            "variety": "ICAR / TNAU Recommended Variety",
            "category": "Field Crop",
            "total_days": total_days,
            "water_req_mm": round(total_days * 4.5),
            "daily_water_mm": 4.5,
            "reference": "ICAR / TNAU Crop Standard (Default)",
            "stages": [
                {"id": 1, "name": "Sowing & Germination", "name_ta": "விதைப்பு மற்றும் முளைப்பு", "start_day": 1, "end_day": max(10, round(total_days * 0.12))},
                {"id": 2, "name": "Vegetative Growth", "name_ta": "செடி வளர்ச்சி", "start_day": max(11, round(total_days * 0.12) + 1), "end_day": round(total_days * 0.40)},
                {"id": 3, "name": "Flowering & Formation", "name_ta": "பூக்கும் பருவம்", "start_day": round(total_days * 0.40) + 1, "end_day": round(total_days * 0.75)},
                {"id": 4, "name": "Maturation & Harvest", "name_ta": "முதிர்ச்சி மற்றும் அறுவடை", "start_day": round(total_days * 0.75) + 1, "end_day": total_days},
            ],
            "irrigations": [
                {"day": 1, "water_mm": 35.0, "desc": "Sowing irrigation", "desc_ta": "விதைப்பு நீர்"},
                {"day": 6, "water_mm": 30.0, "desc": "Life irrigation", "desc_ta": "உயிர் தண்ணீர்"},
                {"day": round(total_days * 0.22), "water_mm": 35.0, "desc": "Vegetative irrigation", "desc_ta": "வளர்ச்சி நீர்"},
                {"day": round(total_days * 0.45), "water_mm": 40.0, "desc": "Flowering irrigation", "desc_ta": "பூக்கும் பருவ நீர்"},
                {"day": round(total_days * 0.68), "water_mm": 40.0, "desc": "Fruit/pod filling irrigation", "desc_ta": "காய் வளர்ச்சி நீர்"},
                {"day": round(total_days * 0.85), "water_mm": 30.0, "desc": "Maturation irrigation", "desc_ta": "முதிர்ச்சி நீர்"},
            ],
            "fertilizers": [
                {"day": 1, "type": "Basal FYM + DAP + MOP", "qty": "5 t FYM + 40 kg DAP + 25 kg MOP / acre"},
                {"day": round(total_days * 0.25), "type": "Top Dressing (Urea)", "qty": "25 kg Urea / acre"},
                {"day": round(total_days * 0.50), "type": "Micronutrient Foliar Booster", "qty": "1% Micronutrient foliar spray / acre"},
            ],
            "weeds_and_maintenance": [
                {"day": 18, "type": "weed_management", "desc": "First manual weeding & inter-cultivation"},
                {"day": round(total_days * 0.42), "type": "maintenance", "desc": "Pest & disease scouting"},
                {"day": total_days, "type": "harvest", "desc": "Harvest at physiological maturity"},
            ],
        }
    return tpl


def _stage_for_day(stages: List[Dict[str, Any]], day_num: int) -> str:
    for s in stages:
        if s["start_day"] <= day_num <= s["end_day"]:
            return s["name"]
    return stages[-1]["name"] if stages else "Vegetative Growth"


class CropScheduleEngine:
    TRACKERS_COL = "crop_trackers"
    SCHEDULES_COL = "crop_schedules"
    VERSIONS_COL = "schedule_versions"

    @classmethod
    def generate_initial_schedule(
        cls,
        crop_id: str,
        crop_name: str,
        planting_date_str: str,
        total_days: Optional[int] = None,
        flow_rate_lpm: Optional[float] = None,
    ) -> Dict[str, Any]:
        tpl = resolve_crop_template(crop_name, total_days)
        plant_dt = datetime.strptime(planting_date_str, "%Y-%m-%d").date()
        stages = tpl["stages"]
        tasks: List[Dict[str, Any]] = []

        # 1. Irrigation tasks
        for idx, irr in enumerate(tpl["irrigations"], start=1):
            d_num = int(irr["day"])
            sched_dt = (plant_dt + timedelta(days=d_num - 1)).strftime("%Y-%m-%d")
            tasks.append({
                "task_id": f"{crop_id}_irr_{idx}",
                "crop_id": crop_id,
                "day_number": d_num,
                "growth_stage": _stage_for_day(stages, d_num),
                "original_scheduled_date": sched_dt,
                "current_scheduled_date": sched_dt,
                "activity_type": "watering",
                "description": irr["desc"],
                "description_ta": irr.get("desc_ta", irr["desc"]),
                "water_quantity_mm": float(irr["water_mm"]),
                "fertilizer_type": None,
                "fertilizer_quantity": None,
                "status": "pending",
                "adjustment_reason": None,
                "adjustment_reason_ta": None,
                "rainfall_event_id": None,
                "schedule_version": 1,
            })

        # 2. Fertilizer tasks
        for idx, fert in enumerate(tpl["fertilizers"], start=1):
            d_num = int(fert["day"])
            sched_dt = (plant_dt + timedelta(days=d_num - 1)).strftime("%Y-%m-%d")
            tasks.append({
                "task_id": f"{crop_id}_fert_{idx}",
                "crop_id": crop_id,
                "day_number": d_num,
                "growth_stage": _stage_for_day(stages, d_num),
                "original_scheduled_date": sched_dt,
                "current_scheduled_date": sched_dt,
                "activity_type": "fertilizer",
                "description": f"{fert['type']} — {fert['qty']}",
                "description_ta": f"{fert['type']} — {fert['qty']}",
                "water_quantity_mm": None,
                "fertilizer_type": fert["type"],
                "fertilizer_quantity": fert["qty"],
                "status": "pending",
                "adjustment_reason": None,
                "adjustment_reason_ta": None,
                "rainfall_event_id": None,
                "schedule_version": 1,
            })

        # 3. Weed management, maintenance & harvest tasks
        for idx, wm in enumerate(tpl["weeds_and_maintenance"], start=1):
            d_num = int(wm["day"])
            sched_dt = (plant_dt + timedelta(days=d_num - 1)).strftime("%Y-%m-%d")
            tasks.append({
                "task_id": f"{crop_id}_maint_{idx}",
                "crop_id": crop_id,
                "day_number": d_num,
                "growth_stage": _stage_for_day(stages, d_num),
                "original_scheduled_date": sched_dt,
                "current_scheduled_date": sched_dt,
                "activity_type": wm["type"],
                "description": wm["desc"],
                "description_ta": wm["desc"],
                "water_quantity_mm": None,
                "fertilizer_type": None,
                "fertilizer_quantity": None,
                "status": "pending",
                "adjustment_reason": None,
                "adjustment_reason_ta": None,
                "rainfall_event_id": None,
                "schedule_version": 1,
            })

        tasks.sort(key=lambda x: (x["current_scheduled_date"], x["day_number"]))
        harvest_date = (plant_dt + timedelta(days=tpl["total_days"] - 1)).strftime("%Y-%m-%d")

        return {
            "template": tpl,
            "tasks": tasks,
            "harvest_date": harvest_date,
        }

    @classmethod
    def save_schedule_version(
        cls,
        crop_id: str,
        user_id: str,
        version: int,
        tasks: List[Dict[str, Any]],
        reason: str,
        rainfall_event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Persist snapshot in schedule_versions
        ver_doc = {
            "_id": f"sver_{crop_id}_v{version}_{uuid.uuid4().hex[:6]}",
            "crop_id": crop_id,
            "user_id": user_id,
            "version": version,
            "reason": reason,
            "rainfall_event_id": rainfall_event_id,
            "tasks": tasks,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        get_collection(cls.VERSIONS_COL).insert_one(ver_doc)

        # Update active schedule in crop_schedules
        sched_col = get_collection(cls.SCHEDULES_COL)
        existing = sched_col.find_one({"crop_id": crop_id, "user_id": user_id})
        if existing:
            sched_col.update_one(
                {"crop_id": crop_id, "user_id": user_id},
                {"$set": {
                    "current_version": version,
                    "tasks": tasks,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }}
            )
        else:
            sched_col.insert_one({
                "_id": f"sched_{crop_id}_{user_id}",
                "crop_id": crop_id,
                "user_id": user_id,
                "current_version": version,
                "tasks": tasks,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
        return ver_doc
