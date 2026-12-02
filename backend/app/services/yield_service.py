import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger("agrisense.yield_service")

BASE_DIR = Path(__file__).resolve().parent.parent
ANALYTICS_PATH = BASE_DIR / "data" / "yield_analytics.json"
MODEL_PATH = BASE_DIR / "models" / "yield_rf_model.joblib"


class YieldPredictionService:
    def __init__(self):
        self.analytics: Dict[str, Any] = {}
        self.model = None
        self.model_loaded = False
        self._load_analytics()
        self._load_model()

    def _load_analytics(self):
        if ANALYTICS_PATH.exists():
            with open(ANALYTICS_PATH, "r", encoding="utf-8") as f:
                self.analytics = json.load(f)

    def _load_model(self):
        if not MODEL_PATH.exists():
            logger.warning(f"[YieldService] Model file not found at {MODEL_PATH}")
            return
        try:
            import joblib
            self.model = joblib.load(MODEL_PATH)
            self.model_loaded = True
            logger.info(f"[YieldService] Loaded Random Forest yield model from {MODEL_PATH}")
        except Exception as e:
            logger.warning(f"[YieldService] Could not load joblib model (serverless fallback active): {e}")
            self.model = None
            self.model_loaded = False

    def get_analytics(self) -> Dict[str, Any]:
        if not self.analytics:
            self._load_analytics()
        return {
            **self.analytics,
            "model_loaded": self.model_loaded,
        }

    def predict(
        self,
        area_id: int,
        item_id: int,
        year: int,
        average_rain_fall_mm_per_year: float,
        pesticides_tonnes: float,
        avg_temp: float,
    ) -> Dict[str, Any]:
        if not self.analytics:
            self._load_analytics()

        crop_stats = self.analytics.get("crop_stats", [])
        crop_info = next((c for c in crop_stats if c["item_id"] == item_id), None)
        if not crop_info:
            raise ValueError(f"Unsupported crop item_id: {item_id}")

        areas = self.analytics.get("areas", [])
        area_info = next((a for a in areas if a["area_id"] == area_id), None)
        area_label = area_info["label"] if area_info else f"Region #{area_id}"

        if self.model_loaded and self.model is not None:
            import pandas as pd

            features_df = pd.DataFrame([{
                "Area": area_id,
                "Item": item_id,
                "Year": year,
                "average_rain_fall_mm_per_year": average_rain_fall_mm_per_year,
                "pesticides_tonnes": pesticides_tonnes,
                "avg_temp": avg_temp,
            }])
            predicted_hg_ha = float(self.model.predict(features_df)[0])
            engine = "Random Forest Regressor (Live ML Model)"
        else:
            # Pure-Python fallback for minimal serverless environments without scikit-learn
            base_yield = crop_info.get("india_avg_yield_hg_ha") if area_id == 42 else None
            if base_yield is None:
                base_yield = crop_info.get("avg_yield_hg_ha", 30000.0)
            rain_opt = crop_info.get("avg_rainfall_mm", 1100.0) or 1100.0
            temp_opt = crop_info.get("avg_temp_c", 24.0) or 24.0
            rain_factor = max(0.75, min(1.20, 1.0 - abs(average_rain_fall_mm_per_year - rain_opt) / (rain_opt * 3.0)))
            temp_factor = max(0.75, min(1.15, 1.0 - abs(avg_temp - temp_opt) * 0.015))
            year_trend = 1.0 + max(-0.1, min(0.2, (year - 2005) * 0.008))
            predicted_hg_ha = float(base_yield * rain_factor * temp_factor * year_trend)
            engine = "Agronomic Baseline Estimator"

        predicted_hg_ha = max(100.0, round(predicted_hg_ha, 2))
        predicted_kg_ha = round(predicted_hg_ha / 10.0, 2)
        predicted_tonnes_ha = round(predicted_hg_ha / 10000.0, 2)
        predicted_quintals_ha = round(predicted_kg_ha / 100.0, 2)
        predicted_tonnes_acre = round(predicted_tonnes_ha * 0.404686, 2)

        crop_avg = crop_info.get("avg_yield_hg_ha", predicted_hg_ha) or predicted_hg_ha
        vs_avg_pct = round(((predicted_hg_ha - crop_avg) / crop_avg) * 100.0, 1)

        best_model_meta = self.analytics.get("best_model", {})

        return {
            "area_id": area_id,
            "area_label": area_label,
            "item_id": item_id,
            "crop_name": crop_info["crop_name"],
            "crop_tamil": crop_info.get("crop_tamil", crop_info["crop_name"]),
            "inputs": {
                "year": year,
                "average_rain_fall_mm_per_year": average_rain_fall_mm_per_year,
                "pesticides_tonnes": pesticides_tonnes,
                "avg_temp": avg_temp,
            },
            "predicted_hg_ha": predicted_hg_ha,
            "predicted_kg_ha": predicted_kg_ha,
            "predicted_tonnes_ha": predicted_tonnes_ha,
            "predicted_quintals_ha": predicted_quintals_ha,
            "predicted_tonnes_acre": predicted_tonnes_acre,
            "crop_global_avg_hg_ha": crop_avg,
            "comparison_vs_avg_pct": vs_avg_pct,
            "model_algorithm": best_model_meta.get("algorithm", "Random Forest"),
            "model_r2_score": best_model_meta.get("r2_score", 0.9833),
            "engine": engine,
        }


yield_service = YieldPredictionService()

