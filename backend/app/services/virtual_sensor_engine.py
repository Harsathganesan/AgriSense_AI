"""
Virtual IoT Sensor Simulation Engine.
Simulates Soil Moisture (%), Temperature (C), Humidity (%), Rainfall (mm), and Soil pH
when physical IoT hardware is not present.
All readings are explicitly labeled as Virtual/Simulated and persisted in MongoDB.
Supports manual sensor overrides for testing.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from app.database import get_collection
from app.services.soil_water_balance import simulate_soil_water_balance


class VirtualSensorEngine:
    COLLECTION = "virtual_sensor_readings"

    @classmethod
    def get_latest_reading(cls, crop_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        col = get_collection(cls.COLLECTION)
        docs = list(col.find({"crop_id": crop_id, "user_id": user_id}).sort("timestamp", -1).limit(1))
        return docs[0] if docs else None

    @classmethod
    def get_readings_history(cls, crop_id: str, user_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        col = get_collection(cls.COLLECTION)
        return list(col.find({"crop_id": crop_id, "user_id": user_id}).sort("timestamp", -1).limit(limit))

    @classmethod
    def simulate_and_store(
        cls,
        crop_id: str,
        user_id: str,
        soil_type: str = "Red Sandy Loam",
        growth_stage: str = "Vegetative Growth",
        crop_category: str = "Field Crop",
        weather_temp_c: float = 28.0,
        weather_humidity_pct: float = 70.0,
        rainfall_mm: float = 0.0,
        irrigation_mm: float = 0.0,
        baseline_ph: float = 6.6,
        initial_moisture_pct: Optional[float] = None,
        source_note: str = "Virtual IoT Water Balance Model",
    ) -> Dict[str, Any]:
        prev = cls.get_latest_reading(crop_id, user_id)
        prev_moisture = (
            float(initial_moisture_pct)
            if initial_moisture_pct is not None
            else (float(prev["soil_moisture_pct"]) if prev else 23.0)
        )
        prev_ph = float(prev["soil_ph"]) if prev and prev.get("soil_ph") is not None else float(baseline_ph)

        wb = simulate_soil_water_balance(
            previous_moisture_pct=prev_moisture,
            rainfall_mm=rainfall_mm,
            irrigation_mm=irrigation_mm,
            soil_type=soil_type,
            growth_stage=growth_stage,
            crop_category=crop_category,
            temperature_c=weather_temp_c,
            humidity_pct=weather_humidity_pct,
        )

        # Slight pH buffering effect under heavy rainfall
        ph_shift = -0.05 if rainfall_mm > 25.0 else 0.0
        sim_ph = round(max(4.5, min(9.0, prev_ph + ph_shift)), 2)

        reading = {
            "_id": f"vsens_{uuid.uuid4().hex[:12]}",
            "crop_id": crop_id,
            "user_id": user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "is_simulated": True,
            "simulation_label": "Virtual / Simulated IoT Sensor",
            "is_manual_override": False,
            "source": source_note,
            "soil_moisture_pct": wb["moisture_after_pct"],
            "temperature_c": round(float(weather_temp_c), 1),
            "humidity_pct": round(float(weather_humidity_pct), 1),
            "rainfall_mm": round(float(rainfall_mm), 1),
            "soil_ph": sim_ph,
            "water_balance": wb,
        }

        col = get_collection(cls.COLLECTION)
        col.insert_one(reading)
        return reading

    @classmethod
    def apply_manual_override(
        cls,
        crop_id: str,
        user_id: str,
        soil_moisture_pct: Optional[float] = None,
        temperature_c: Optional[float] = None,
        humidity_pct: Optional[float] = None,
        rainfall_mm: Optional[float] = None,
        soil_ph: Optional[float] = None,
    ) -> Dict[str, Any]:
        prev = cls.get_latest_reading(crop_id, user_id) or {}
        reading = {
            "_id": f"vsens_{uuid.uuid4().hex[:12]}",
            "crop_id": crop_id,
            "user_id": user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "is_simulated": True,
            "simulation_label": "Virtual / Simulated IoT Sensor (Manual Override)",
            "is_manual_override": True,
            "source": "Manual Test Override",
            "soil_moisture_pct": round(float(soil_moisture_pct if soil_moisture_pct is not None else prev.get("soil_moisture_pct", 23.0)), 1),
            "temperature_c": round(float(temperature_c if temperature_c is not None else prev.get("temperature_c", 28.0)), 1),
            "humidity_pct": round(float(humidity_pct if humidity_pct is not None else prev.get("humidity_pct", 70.0)), 1),
            "rainfall_mm": round(float(rainfall_mm if rainfall_mm is not None else prev.get("rainfall_mm", 0.0)), 1),
            "soil_ph": round(float(soil_ph if soil_ph is not None else prev.get("soil_ph", 6.6)), 2),
            "water_balance": prev.get("water_balance"),
        }
        col = get_collection(cls.COLLECTION)
        col.insert_one(reading)
        return reading

