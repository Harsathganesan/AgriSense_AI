import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.services.nasa_service import NASAService

logger = logging.getLogger("agrisense.weather_service")

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# In-memory TTL cache to avoid unnecessary repeated external API requests
_FORECAST_CACHE: Dict[Tuple[float, float], Tuple[float, Dict[str, Any]]] = {}
_HISTORY_CACHE: Dict[Tuple[float, float, str, str], Tuple[float, Dict[str, Any]]] = {}

FORECAST_TTL_SECONDS = 600   # 10 minutes
HISTORY_TTL_SECONDS = 1800   # 30 minutes


def _validate_coords(latitude: float, longitude: float) -> Tuple[float, float]:
    if not (-90.0 <= latitude <= 90.0):
        raise ValueError("Latitude must be between -90 and 90 degrees.")
    if not (-180.0 <= longitude <= 180.0):
        raise ValueError("Longitude must be between -180 and 180 degrees.")
    return round(float(latitude), 4), round(float(longitude), 4)


def _weather_code_label(code: Optional[int]) -> Dict[str, str]:
    if code is None:
        return {"en": "Unavailable", "ta": "தகவல் இல்லை"}
    if code == 0:
        return {"en": "Clear Sky", "ta": "தெளிவான வானம்"}
    if code in (1, 2, 3):
        return {"en": "Partly Cloudy", "ta": "பகுதி மேகமூட்டம்"}
    if code in (45, 48):
        return {"en": "Foggy", "ta": "பனிமூட்டம்"}
    if code in (51, 53, 55, 56, 57):
        return {"en": "Drizzle", "ta": "லேசான தூறல்"}
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return {"en": "Rain Showers", "ta": "மழைப்பொழிவு"}
    if code in (95, 96, 99):
        return {"en": "Thunderstorm", "ta": "இடி மின்னலுடன் மழை"}
    return {"en": "Cloudy / Overcast", "ta": "மேகமூட்டம்"}


def evaluate_smart_irrigation(
    next_24h_rain_mm: float,
    next_72h_rain_mm: float,
    max_prob_24h: int,
    soil_moisture_pct: Optional[float],
    soil_moisture_source: str,
    crop_name: Optional[str] = None,
    crop_daily_water_mm: float = 5.0,
) -> Dict[str, Any]:
    """
    Evaluates irrigation recommendation using expected forecast rainfall (in mm),
    soil moisture, and crop water requirements.
    Never stops irrigation based on rainfall probability alone; relies on expected mm.
    Does not invent soil moisture readings.
    """
    crop_label = crop_name or "Active Crop"
    sm_known = soil_moisture_pct is not None

    # Decision thresholds based on expected rainfall in mm (not probability alone)
    if next_24h_rain_mm >= 12.0:
        action = "postpone"
        badge_en = "Postpone Irrigation"
        badge_ta = "பாசனத்தை ஒத்திவைக்கவும்"
        reason_en = (
            f"Forecast indicates {next_24h_rain_mm:.1f} mm of rainfall over the next 24 hours "
            f"(model estimate, max probability {max_prob_24h}%), which exceeds {crop_label}'s "
            f"daily requirement ({crop_daily_water_mm:.1f} mm/day). Postpone irrigation to avoid "
            f"waterlogging and nutrient leaching, and verify field conditions after rain."
        )
        reason_ta = (
            f"அடுத்த 24 மணி நேரத்தில் {next_24h_rain_mm:.1f} மி.மீ மழை எதிர்பார்க்கப்படுகிறது "
            f"(கணிப்பு, அதிகபட்ச வாய்ப்பு {max_prob_24h}%). இது {crop_label} பயிரின் தினசரி நீர் "
            f"தேவையை ({crop_daily_water_mm:.1f} மி.மீ) விட அதிகம் என்பதால் பாசனத்தை ஒத்திவைக்கவும்."
        )
    elif next_24h_rain_mm >= 5.0 and sm_known and soil_moisture_pct >= 22.0:
        action = "delay"
        badge_en = "Delay & Monitor"
        badge_ta = "தாமதப்படுத்தி கண்காணிக்கவும்"
        reason_en = (
            f"Expected rainfall ({next_24h_rain_mm:.1f} mm in 24h; {next_72h_rain_mm:.1f} mm in 72h) "
            f"combined with adequate soil moisture ({soil_moisture_pct:.1f}%, {soil_moisture_source}) "
            f"supports delaying irrigation by 24 hours. Re-check soil moisture before watering."
        )
        reason_ta = (
            f"எதிர்பார்க்கப்படும் மழை ({next_24h_rain_mm:.1f} மி.மீ) மற்றும் போதுமான மண் ஈரப்பதம் "
            f"({soil_moisture_pct:.1f}%) காரணமாக 24 மணி நேரம் பாசனத்தைத் தாமதப்படுத்தி கண்காணிக்கவும்."
        )
    elif sm_known and soil_moisture_pct < 20.0:
        action = "irrigate"
        badge_en = "Irrigate Recommended"
        badge_ta = "பாசனம் செய்யவும்"
        deficit_mm = round(max(5.0, crop_daily_water_mm * 2.5 - next_24h_rain_mm), 1)
        reason_en = (
            f"Expected 24h rainfall is low ({next_24h_rain_mm:.1f} mm; probability {max_prob_24h}%) "
            f"and root-zone soil moisture is low ({soil_moisture_pct:.1f}%, {soil_moisture_source}). "
            f"Apply ~{deficit_mm} mm irrigation for {crop_label} (daily need: {crop_daily_water_mm:.1f} mm/day)."
        )
        reason_ta = (
            f"அடுத்த 24 மணி நேர மழை எதிர்பார்ப்பு குறைவு ({next_24h_rain_mm:.1f} மி.மீ) மற்றும் மண் ஈரப்பதம் "
            f"குறைவாக உள்ளது ({soil_moisture_pct:.1f}%). {crop_label} பயிருக்கு ~{deficit_mm} மி.மீ பாசனம் அளிக்கவும்."
        )
    elif next_24h_rain_mm < 5.0:
        action = "irrigate"
        badge_en = "Schedule Irrigation"
        badge_ta = "பாசனம் திட்டமிடவும்"
        sm_text = f"{soil_moisture_pct:.1f}% ({soil_moisture_source})" if sm_known else "no live soil sensor reading available"
        reason_en = (
            f"Minimal rainfall is forecast over the next 24h ({next_24h_rain_mm:.1f} mm; "
            f"72h total: {next_72h_rain_mm:.1f} mm). Note: even if rain probability is {max_prob_24h}%, "
            f"expected volume in mm is insufficient. Current soil moisture: {sm_text}. "
            f"Irrigate according to {crop_label}'s {crop_daily_water_mm:.1f} mm/day requirement."
        )
        reason_ta = (
            f"அடுத்த 24 மணி நேரத்தில் போதுமான மழை எதிர்பார்க்கப்படவில்லை ({next_24h_rain_mm:.1f} மி.மீ). "
            f"மண் ஈரப்பதம் ({sm_text}) மற்றும் பயிர் தேவைக்கு ({crop_daily_water_mm:.1f} மி.மீ/நாள்) ஏற்ப பாசனம் செய்யவும்."
        )
    else:
        action = "monitor"
        badge_en = "Monitor Field Moisture"
        badge_ta = "வயல் ஈரப்பதத்தை சரிபார்க்கவும்"
        reason_en = (
            f"Light rainfall ({next_24h_rain_mm:.1f} mm) is forecast in the next 24h. "
            f"Verify physical topsoil moisture before irrigating {crop_label}."
        )
        reason_ta = (
            f"அடுத்த 24 மணி நேரத்தில் லேசான மழை ({next_24h_rain_mm:.1f} மி.மீ) எதிர்பார்க்கப்படுகிறது. "
            f"பாசனத்திற்கு முன் வயல் ஈரப்பதத்தை சரிபார்க்கவும்."
        )

    return {
        "action": action,
        "badge_en": badge_en,
        "badge_ta": badge_ta,
        "reason_en": reason_en,
        "reason_ta": reason_ta,
        "expected_rainfall_24h_mm": round(next_24h_rain_mm, 1),
        "expected_rainfall_72h_mm": round(next_72h_rain_mm, 1),
        "max_rain_probability_24h_pct": max_prob_24h,
        "soil_moisture_pct": round(soil_moisture_pct, 1) if sm_known else None,
        "soil_moisture_source": soil_moisture_source,
        "crop_name": crop_label,
        "crop_daily_water_mm": round(crop_daily_water_mm, 1),
        "forecast_disclaimer": "Forecast rainfall values are Open-Meteo weather model estimates, not measured rainfall.",
    }


class WeatherService:
    @classmethod
    async def get_forecast_weather(
        cls,
        latitude: float,
        longitude: float,
        soil_moisture_pct: Optional[float] = None,
        crop_name: Optional[str] = None,
        crop_daily_water_mm: float = 5.0,
    ) -> Dict[str, Any]:
        lat, lon = _validate_coords(latitude, longitude)
        cache_key = (round(lat, 3), round(lon, 3))
        now_ts = time.time()

        raw_data = None
        if cache_key in _FORECAST_CACHE:
            ts, cached = _FORECAST_CACHE[cache_key]
            if now_ts - ts < FORECAST_TTL_SECONDS:
                raw_data = cached

        if raw_data is None:
            params = {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code",
                "hourly": "precipitation,precipitation_probability,temperature_2m,relative_humidity_2m",
                "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min",
                "timezone": "auto",
                "forecast_days": 7,
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(OPEN_METEO_FORECAST_URL, params=params)
                if resp.status_code != 200:
                    raise RuntimeError(f"Weather provider returned HTTP {resp.status_code}")
                raw_data = resp.json()
                _FORECAST_CACHE[cache_key] = (now_ts, raw_data)

        current_raw = raw_data.get("current", {})
        hourly_raw = raw_data.get("hourly", {})
        daily_raw = raw_data.get("daily", {})

        # Current weather (Open-Meteo model analysis / nowcast)
        wcode = current_raw.get("weather_code")
        wlabel = _weather_code_label(wcode)
        current_weather = {
            "time": current_raw.get("time"),
            "temperature_c": current_raw.get("temperature_2m"),
            "relative_humidity_pct": current_raw.get("relative_humidity_2m"),
            "precipitation_mm": current_raw.get("precipitation", 0.0),
            "rain_mm": current_raw.get("rain", 0.0),
            "weather_code": wcode,
            "condition_en": wlabel["en"],
            "condition_ta": wlabel["ta"],
            "data_type": "Model Estimate (Open-Meteo Current)",
        }

        # Hourly forecast (next 24 hours from current hour)
        h_times = hourly_raw.get("time", []) or []
        h_precip = hourly_raw.get("precipitation", []) or []
        h_prob = hourly_raw.get("precipitation_probability", []) or []
        h_temp = hourly_raw.get("temperature_2m", []) or []
        h_rh = hourly_raw.get("relative_humidity_2m", []) or []

        # Align start index to current hour if available
        start_idx = 0
        cur_time = current_raw.get("time")
        if cur_time and h_times:
            cur_prefix = str(cur_time)[:13]
            for i, t_str in enumerate(h_times):
                if str(t_str).startswith(cur_prefix):
                    start_idx = i
                    break

        hourly_24h: List[Dict[str, Any]] = []
        for i in range(start_idx, min(start_idx + 24, len(h_times))):
            t_str = str(h_times[i])
            p_mm = float(h_precip[i]) if i < len(h_precip) and h_precip[i] is not None else 0.0
            prob = int(h_prob[i]) if i < len(h_prob) and h_prob[i] is not None else 0
            temp_v = float(h_temp[i]) if i < len(h_temp) and h_temp[i] is not None else None
            rh_v = float(h_rh[i]) if i < len(h_rh) and h_rh[i] is not None else None
            hourly_24h.append({
                "time": t_str,
                "hour_label": t_str[11:16] if len(t_str) >= 16 else t_str,
                "precipitation_mm": round(p_mm, 2),
                "rain_probability_pct": prob,
                "temperature_c": round(temp_v, 1) if temp_v is not None else None,
                "relative_humidity_pct": round(rh_v, 1) if rh_v is not None else None,
            })

        next_24h_rain_mm = round(sum(h["precipitation_mm"] for h in hourly_24h), 1)
        max_prob_24h = max((h["rain_probability_pct"] for h in hourly_24h), default=0)

        # Daily 7-day forecast
        d_times = daily_raw.get("time", []) or []
        d_precip = daily_raw.get("precipitation_sum", []) or []
        d_prob = daily_raw.get("precipitation_probability_max", []) or []
        d_tmax = daily_raw.get("temperature_2m_max", []) or []
        d_tmin = daily_raw.get("temperature_2m_min", []) or []

        daily_7d: List[Dict[str, Any]] = []
        for i in range(len(d_times)):
            p_sum = float(d_precip[i]) if i < len(d_precip) and d_precip[i] is not None else 0.0
            p_prob = int(d_prob[i]) if i < len(d_prob) and d_prob[i] is not None else 0
            tmax_v = float(d_tmax[i]) if i < len(d_tmax) and d_tmax[i] is not None else None
            tmin_v = float(d_tmin[i]) if i < len(d_tmin) and d_tmin[i] is not None else None
            daily_7d.append({
                "date": d_times[i],
                "total_rainfall_mm": round(p_sum, 1),
                "max_rain_probability_pct": p_prob,
                "temp_max_c": round(tmax_v, 1) if tmax_v is not None else None,
                "temp_min_c": round(tmin_v, 1) if tmin_v is not None else None,
            })

        next_72h_rain_mm = round(sum(d["total_rainfall_mm"] for d in daily_7d[:3]), 1)

        # Determine soil moisture without inventing sensor readings
        if soil_moisture_pct is not None:
            sm_val = float(soil_moisture_pct)
            sm_source = "Farm Soil Input"
        else:
            sat_layers = NASAService.get_satellite_layer_metrics(lat, lon)
            smap_val = sat_layers.get("smap_soil_moisture", {}).get("volumetric_moisture_pct")
            if smap_val is not None:
                sm_val = float(smap_val)
                sm_source = "NASA SMAP Satellite Model Estimate"
            else:
                sm_val = None
                sm_source = "No Soil Sensor Reading"

        irrigation = evaluate_smart_irrigation(
            next_24h_rain_mm=next_24h_rain_mm,
            next_72h_rain_mm=next_72h_rain_mm,
            max_prob_24h=max_prob_24h,
            soil_moisture_pct=sm_val,
            soil_moisture_source=sm_source,
            crop_name=crop_name,
            crop_daily_water_mm=crop_daily_water_mm,
        )

        return {
            "location": {
                "latitude": lat,
                "longitude": lon,
                "timezone": raw_data.get("timezone", "UTC"),
            },
            "current": current_weather,
            "hourly_24h": hourly_24h,
            "next_24h_summary": {
                "total_rainfall_mm": next_24h_rain_mm,
                "max_rain_probability_pct": max_prob_24h,
                "data_type": "Forecast (Open-Meteo)",
            },
            "daily_7d": daily_7d,
            "irrigation_recommendation": irrigation,
            "metadata": {
                "provider": "Open-Meteo Forecast API",
                "data_classification": "Estimated / Model Forecast (Not Physical Rain Gauge)",
                "last_updated_utc": datetime.now(timezone.utc).isoformat(),
            },
        }

    @classmethod
    async def get_historical_rainfall(
        cls,
        latitude: float,
        longitude: float,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        lat, lon = _validate_coords(latitude, longitude)

        today_utc = datetime.now(timezone.utc).date()
        # Open-Meteo archive has ~5 day reanalysis delay; also clamp to real-world dates
        max_archive_date = min(today_utc - timedelta(days=5), datetime(2026, 12, 1).date())
        if not end_date:
            end_dt = max_archive_date
        else:
            try:
                end_dt = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("end_date must be in YYYY-MM-DD format.")

        if not start_date:
            start_dt = end_dt - timedelta(days=14)
        else:
            try:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("start_date must be in YYYY-MM-DD format.")

        if start_dt > end_dt:
            raise ValueError("start_date cannot be after end_date.")
        if (end_dt - start_dt).days > 92:
            raise ValueError("Historical range cannot exceed 92 days per request.")

        s_str = start_dt.strftime("%Y-%m-%d")
        e_str = end_dt.strftime("%Y-%m-%d")
        cache_key = (round(lat, 3), round(lon, 3), s_str, e_str)
        now_ts = time.time()

        raw_data = None
        if cache_key in _HISTORY_CACHE:
            ts, cached = _HISTORY_CACHE[cache_key]
            if now_ts - ts < HISTORY_TTL_SECONDS:
                raw_data = cached

        if raw_data is None:
            params = {
                "latitude": lat,
                "longitude": lon,
                "start_date": s_str,
                "end_date": e_str,
                "daily": "precipitation_sum,rain_sum,temperature_2m_max,temperature_2m_min",
                "timezone": "auto",
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(OPEN_METEO_ARCHIVE_URL, params=params)
                if resp.status_code != 200:
                    raise RuntimeError(f"Historical weather provider returned HTTP {resp.status_code}")
                raw_data = resp.json()
                _HISTORY_CACHE[cache_key] = (now_ts, raw_data)

        daily = raw_data.get("daily", {})
        dates = daily.get("time", []) or []
        precip = daily.get("precipitation_sum", []) or []
        rain = daily.get("rain_sum", []) or []
        tmax = daily.get("temperature_2m_max", []) or []
        tmin = daily.get("temperature_2m_min", []) or []

        records: List[Dict[str, Any]] = []
        for i, d_str in enumerate(dates):
            p_val = float(precip[i]) if i < len(precip) and precip[i] is not None else 0.0
            r_val = float(rain[i]) if i < len(rain) and rain[i] is not None else p_val
            records.append({
                "date": d_str,
                "precipitation_mm": round(p_val, 1),
                "rain_mm": round(r_val, 1),
                "temp_max_c": round(float(tmax[i]), 1) if i < len(tmax) and tmax[i] is not None else None,
                "temp_min_c": round(float(tmin[i]), 1) if i < len(tmin) and tmin[i] is not None else None,
            })

        total_rain = round(sum(r["precipitation_mm"] for r in records), 1)
        rainy_days = sum(1 for r in records if r["precipitation_mm"] >= 1.0)

        return {
            "location": {"latitude": lat, "longitude": lon},
            "period": {"start_date": s_str, "end_date": e_str},
            "summary": {
                "total_rainfall_mm": total_rain,
                "rainy_days_count": rainy_days,
                "days_count": len(records),
            },
            "records": records,
            "metadata": {
                "provider": "Open-Meteo Historical Weather Archive API",
                "data_classification": "Historical Reanalysis Archive",
                "last_updated_utc": datetime.now(timezone.utc).isoformat(),
            },
        }

