from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.services.yield_service import yield_service

router = APIRouter(prefix="/yield", tags=["Crop Yield Prediction"])


class YieldPredictRequest(BaseModel):
    area_id: int = Field(42, ge=0, le=200, description="Encoded Area/Country ID (42 = India)")
    item_id: int = Field(4, ge=0, le=9, description="Encoded Crop Item ID (0-9)")
    year: int = Field(2024, ge=1990, le=2035, description="Cultivation Year")
    average_rain_fall_mm_per_year: float = Field(1200.0, ge=0.0, le=10000.0)
    pesticides_tonnes: float = Field(25000.0, ge=0.0, le=500000.0)
    avg_temp: float = Field(27.5, ge=-10.0, le=55.0)


@router.get("/analytics")
async def get_yield_analytics():
    """Returns cleaned dataset statistics, model comparison, feature importance, and options."""
    return yield_service.get_analytics()


@router.post("/predict")
async def predict_crop_yield(req: YieldPredictRequest):
    """Predicts crop yield in hg/ha, kg/ha, and tonnes/ha using trained Random Forest Regressor."""
    try:
        return yield_service.predict(
            area_id=req.area_id,
            item_id=req.item_id,
            year=req.year,
            average_rain_fall_mm_per_year=req.average_rain_fall_mm_per_year,
            pesticides_tonnes=req.pesticides_tonnes,
            avg_temp=req.avg_temp,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Yield prediction failed: {e}")

