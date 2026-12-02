import logging
from typing import Optional
import httpx
from fastapi import APIRouter, HTTPException, Query
from app.services.weather_service import WeatherService

logger = logging.getLogger("agrisense.weather_routes")

router = APIRouter(prefix="/weather", tags=["Live Weather & Smart Irrigation"])


@router.get("")
@router.get("/current")
@router.get("/forecast")
async def get_live_weather(
    latitude: float = Query(..., description="Farm latitude (-90 to 90)"),
    longitude: float = Query(..., description="Farm longitude (-180 to 180)"),
    soil_moisture_pct: Optional[float] = Query(None, ge=0.0, le=100.0),
    crop_name: Optional[str] = Query(None),
    crop_daily_water_mm: float = Query(5.0, ge=0.5, le=30.0),
):
    """
    Fetch Open-Meteo current weather, 24h hourly rainfall & probability,
    7-day daily rainfall forecast, and smart irrigation recommendation.
    """
    try:
        return await WeatherService.get_forecast_weather(
            latitude=latitude,
            longitude=longitude,
            soil_moisture_pct=soil_moisture_pct,
            crop_name=crop_name,
            crop_daily_water_mm=crop_daily_water_mm,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Weather service timed out. Please try again.")
    except Exception as e:
        logger.error(f"[Weather Route] Forecast error: {e}")
        raise HTTPException(status_code=503, detail="Live weather data is temporarily unavailable.")


@router.get("/historical")
@router.get("/history")
async def get_historical_weather(
    latitude: float = Query(..., description="Farm latitude (-90 to 90)"),
    longitude: float = Query(..., description="Farm longitude (-180 to 180)"),
    start_date: Optional[str] = Query(None, description="Start date YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="End date YYYY-MM-DD"),
):
    """
    Fetch Open-Meteo Historical Weather API daily rainfall records for selected dates.
    """
    try:
        return await WeatherService.get_historical_rainfall(
            latitude=latitude,
            longitude=longitude,
            start_date=start_date,
            end_date=end_date,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Historical weather service timed out. Please try again.")
    except Exception as e:
        logger.error(f"[Weather Route] Historical error: {e}")
        raise HTTPException(status_code=503, detail="Historical weather data is temporarily unavailable.")

