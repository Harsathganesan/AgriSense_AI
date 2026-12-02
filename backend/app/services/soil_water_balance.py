"""
Dynamic Soil Water Balance Model for Virtual IoT Soil Moisture Estimation.

Assumptions & Scientific Basis:
1. Root-zone depth (mm) scales with crop growth stage (shallow at germination, deeper at mid-season).
2. Rainfall does NOT add directly 1:1 to soil moisture %. Instead, effective rainfall is computed
   using soil-specific runoff coefficient and infiltration efficiency.
3. Deep percolation / drainage removes water above Field Capacity (FC).
4. Crop Evapotranspiration (ETc = ETo * Kc) depletes root-zone moisture daily based on
   ambient temperature, relative humidity, and crop stage coefficient (Kc).
5. Volumetric soil moisture (%) = (water_stored_mm / root_depth_mm) * 100, bounded between
   residual moisture (5%) and soil saturation (%).
"""

from typing import Any, Dict

SOIL_HYDRAULIC_PROFILES: Dict[str, Dict[str, float]] = {
    "alluvial": {
        "field_capacity_pct": 32.0,
        "wilting_point_pct": 14.0,
        "saturation_pct": 45.0,
        "infiltration_efficiency": 0.85,
        "runoff_coeff": 0.12,
        "drainage_rate": 0.45,
        "optimal_min_pct": 22.0,
    },
    "black": {
        "field_capacity_pct": 38.0,
        "wilting_point_pct": 18.0,
        "saturation_pct": 50.0,
        "infiltration_efficiency": 0.72,
        "runoff_coeff": 0.22,
        "drainage_rate": 0.25,
        "optimal_min_pct": 25.0,
    },
    "clay": {
        "field_capacity_pct": 36.0,
        "wilting_point_pct": 17.0,
        "saturation_pct": 48.0,
        "infiltration_efficiency": 0.70,
        "runoff_coeff": 0.24,
        "drainage_rate": 0.28,
        "optimal_min_pct": 24.0,
    },
    "red_sandy_loam": {
        "field_capacity_pct": 26.0,
        "wilting_point_pct": 10.0,
        "saturation_pct": 40.0,
        "infiltration_efficiency": 0.90,
        "runoff_coeff": 0.10,
        "drainage_rate": 0.65,
        "optimal_min_pct": 19.0,
    },
    "sandy": {
        "field_capacity_pct": 20.0,
        "wilting_point_pct": 8.0,
        "saturation_pct": 36.0,
        "infiltration_efficiency": 0.94,
        "runoff_coeff": 0.06,
        "drainage_rate": 0.80,
        "optimal_min_pct": 16.0,
    },
}


def get_soil_profile(soil_type: str) -> Dict[str, float]:
    s = (soil_type or "").lower()
    if "black" in s or "கரிசல்" in s:
        return SOIL_HYDRAULIC_PROFILES["black"]
    if "clay" in s or "களிமண்" in s:
        return SOIL_HYDRAULIC_PROFILES["clay"]
    if "alluvial" in s or "loam" in s and "red" not in s and "sandy" not in s or "வண்டல்" in s:
        return SOIL_HYDRAULIC_PROFILES["alluvial"]
    if "sandy" in s and "loam" not in s:
        return SOIL_HYDRAULIC_PROFILES["sandy"]
    return SOIL_HYDRAULIC_PROFILES["red_sandy_loam"]


def get_crop_stage_params(growth_stage: str, crop_category: str = "Field Crop") -> Dict[str, float]:
    st = (growth_stage or "").lower()
    is_paddy = "rice" in crop_category.lower() or "paddy" in crop_category.lower() or "cereal" in crop_category.lower()
    base_root = 250.0 if is_paddy else 320.0

    if any(k in st for k in ("sow", "germinat", "transplant", "seedling")):
        return {"kc": 0.55, "root_depth_mm": round(base_root * 0.55, 1)}
    if any(k in st for k in ("vegetat", "tiller", "branch")):
        return {"kc": 0.85, "root_depth_mm": round(base_root * 0.85, 1)}
    if any(k in st for k in ("flower", "peg", "panicle", "pod")):
        return {"kc": 1.10, "root_depth_mm": base_root}
    return {"kc": 0.70, "root_depth_mm": base_root}


def simulate_soil_water_balance(
    previous_moisture_pct: float,
    rainfall_mm: float = 0.0,
    irrigation_mm: float = 0.0,
    soil_type: str = "Red Sandy Loam",
    growth_stage: str = "Vegetative Growth",
    crop_category: str = "Field Crop",
    temperature_c: float = 28.0,
    humidity_pct: float = 70.0,
    days: int = 1,
) -> Dict[str, Any]:
    """
    Computes updated root-zone volumetric soil moisture (%) using a physically grounded
    daily soil water balance equation.
    """
    profile = get_soil_profile(soil_type)
    stage_params = get_crop_stage_params(growth_stage, crop_category)

    fc = profile["field_capacity_pct"]
    wp = profile["wilting_point_pct"]
    sat = profile["saturation_pct"]
    root_depth_mm = stage_params["root_depth_mm"]
    kc = stage_params["kc"]

    # Estimate reference evapotranspiration ETo (simplified Hargreaves/Penman approximation)
    eto_daily = max(2.2, min(7.5, 0.16 * max(10.0, temperature_c) * (1.0 - max(0.0, humidity_pct - 40.0) / 140.0)))
    etc_mm = round(eto_daily * kc * max(1, days), 2)

    # Effective rainfall (accounting for surface runoff and infiltration efficiency)
    runoff_mm = round(max(0.0, rainfall_mm) * profile["runoff_coeff"], 2)
    infiltrated_rain_mm = round((max(0.0, rainfall_mm) - runoff_mm) * profile["infiltration_efficiency"], 2)
    effective_rainfall_mm = round(infiltrated_rain_mm, 2)

    # Convert previous moisture % to stored water in mm
    prev_water_mm = (max(5.0, min(sat, previous_moisture_pct)) / 100.0) * root_depth_mm
    new_water_mm = prev_water_mm + effective_rainfall_mm + max(0.0, irrigation_mm) - etc_mm

    # Compute raw moisture % before drainage
    raw_moisture_pct = (new_water_mm / root_depth_mm) * 100.0

    # Deep percolation / drainage if above field capacity
    drainage_mm = 0.0
    if raw_moisture_pct > fc:
        excess_pct = raw_moisture_pct - fc
        drained_pct = excess_pct * profile["drainage_rate"]
        drainage_mm = round((drained_pct / 100.0) * root_depth_mm, 2)
        raw_moisture_pct -= drained_pct

    final_moisture_pct = round(max(5.0, min(sat, raw_moisture_pct)), 1)
    optimal_min = profile["optimal_min_pct"]

    return {
        "moisture_before_pct": round(previous_moisture_pct, 1),
        "moisture_after_pct": final_moisture_pct,
        "effective_rainfall_mm": effective_rainfall_mm,
        "runoff_mm": runoff_mm,
        "drainage_mm": drainage_mm,
        "etc_mm": etc_mm,
        "root_depth_mm": root_depth_mm,
        "field_capacity_pct": fc,
        "wilting_point_pct": wp,
        "optimal_min_pct": optimal_min,
        "is_sufficient_for_crop": final_moisture_pct >= optimal_min,
        "moisture_deficit_mm": round(max(0.0, ((optimal_min - final_moisture_pct) / 100.0) * root_depth_mm), 1),
    }

