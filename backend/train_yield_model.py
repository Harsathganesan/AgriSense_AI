import json
import os
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeRegressor

BASE_DIR = Path(__file__).resolve().parent
RAW_CSV = BASE_DIR.parent / "frontend" / "cleaned_crop_yield.csv"
CLEAN_CSV = BASE_DIR / "app" / "data" / "cleaned_crop_yield.csv"
MODEL_PATH = BASE_DIR / "app" / "models" / "yield_rf_model.joblib"
ANALYTICS_PATH = BASE_DIR / "app" / "data" / "yield_analytics.json"

CROP_LABELS = {
    0: "Cassava",
    1: "Maize",
    2: "Plantains and others",
    3: "Potatoes",
    4: "Rice, paddy",
    5: "Sorghum",
    6: "Soybeans",
    7: "Sweet potatoes",
    8: "Wheat",
    9: "Yams",
}

CROP_TAMIL_LABELS = {
    "Cassava": "மரவள்ளிக்கிழங்கு (Cassava)",
    "Maize": "மக்காச்சோளம் (Maize)",
    "Plantains and others": "வாழை (Plantains)",
    "Potatoes": "உருளைக்கிழங்கு (Potatoes)",
    "Rice, paddy": "நெல் (Rice, paddy)",
    "Sorghum": "சோளம் (Sorghum)",
    "Soybeans": "சோயாபீன்ஸ் (Soybeans)",
    "Sweet potatoes": "சர்க்கரைவள்ளிக்கிழங்கு (Sweet potatoes)",
    "Wheat": "கோதுமை (Wheat)",
    "Yams": "சேனைக்கிழங்கு (Yams)",
}

# Known primary Area codes in FAO yield_df LabelEncoder order
HIGHLIGHTED_AREAS = {
    42: "India",
    0: "Albania",
    1: "Algeria",
    3: "Argentina",
    4: "Armenia",
    5: "Australia",
    8: "Bangladesh",
    11: "Brazil",
    16: "Canada",
    20: "Colombia",
    26: "Egypt",
    30: "France",
    32: "Germany",
    43: "Indonesia",
    48: "Japan",
    50: "Kenya",
    60: "Mexico",
    66: "Nepal",
    70: "Pakistan",
    79: "South Africa",
    81: "Spain",
    82: "Sri Lanka",
    89: "Thailand",
    92: "Turkey",
    95: "United Kingdom",
}


def main():
    source_path = RAW_CSV if RAW_CSV.exists() else CLEAN_CSV
    print(f"Loading dataset from: {source_path}")
    df_raw = pd.read_csv(source_path)

    # pyrefly: ignore[unnecessary-type-conversion]
    raw_rows = int(df_raw.shape[0])
    missing_before = int(df_raw.isnull().sum().sum())
    duplicates_count = int(df_raw.duplicated().sum())

    # Clean dataset: drop exact duplicates and any invalid/null rows
    df = df_raw.drop_duplicates().dropna().copy()
    df = df[df["hg/ha_yield"] > 0]
    df = df.reset_index(drop=True)

    CLEAN_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_CSV, index=False)
    print(f"Saved cleaned dataset ({df.shape[0]} rows, {duplicates_count} duplicates removed) -> {CLEAN_CSV}")

    # Features & Target matching the project schema
    feature_cols = [
        "Area",
        "Item",
        "Year",
        "average_rain_fall_mm_per_year",
        "pesticides_tonnes",
        "avg_temp",
    ]
    target_col = "hg/ha_yield"

    X = df[feature_cols]
    y = df[target_col]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    models = {
        "Random Forest": RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),
        "Decision Tree": DecisionTreeRegressor(random_state=42),
        "HistGradientBoosting (XGBoost-class)": HistGradientBoostingRegressor(random_state=42),
        "Gradient Boosting": GradientBoostingRegressor(random_state=42),
        "Linear Regression": LinearRegression(),
    }

    comparison = []
    best_model = None
    best_r2 = -float("inf")
    best_name = ""

    for name, model in models.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        r2 = float(r2_score(y_test, preds))
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))

        comparison.append({
            "algorithm": name,
            "r2_score": round(r2, 4),
            "mae_hg_ha": round(mae, 2),
            "rmse_hg_ha": round(rmse, 2),
        })
        print(f"  {name:38s} | R2: {r2:.4f} | MAE: {mae:,.1f} | RMSE: {rmse:,.1f}")

        if r2 > best_r2:
            best_r2 = r2
            best_model = model
            best_name = name

    # Sort comparison descending by R2
    comparison.sort(key=lambda x: x["r2_score"], reverse=True)

    # Save best model (Random Forest)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_model, MODEL_PATH, compress=3)
    model_size_mb = os.path.getsize(MODEL_PATH) / (1024 * 1024)
    print(f"Saved best model ({best_name}) -> {MODEL_PATH} ({model_size_mb:.2f} MB)")

    # Feature importance from Random Forest
    rf_model = models["Random Forest"]
    feature_label_map = {
        "Item": "Crop Type (Item)",
        "pesticides_tonnes": "Pesticides Used",
        "avg_temp": "Average Temperature",
        "average_rain_fall_mm_per_year": "Rainfall",
        "Area": "Area",
        "Year": "Year",
    }
    feature_importance = []
    for col, imp in zip(feature_cols, rf_model.feature_importances_):
        feature_importance.append({
            "feature": col,
            "label": feature_label_map.get(col, col),
            "importance_pct": round(float(imp) * 100, 2),
        })
    feature_importance.sort(key=lambda x: x["importance_pct"], reverse=True)

    # Compute summary stats & per-crop baselines (especially for India = Area 42)
    desc = df.describe().round(2).to_dict()
    crop_stats = []
    for item_id, crop_name in CROP_LABELS.items():
        sub = df[df["Item"] == item_id]
        india_sub = sub[sub["Area"] == 42]
        crop_stats.append({
            "item_id": item_id,
            "crop_name": crop_name,
            "crop_tamil": CROP_TAMIL_LABELS.get(crop_name, crop_name),
            "records": len(sub),
            # pyrefly: ignore[bad-argument-type]
            "avg_yield_hg_ha": round(float(sub["hg/ha_yield"].mean()), 2),
            # pyrefly: ignore[bad-argument-type]
            "india_avg_yield_hg_ha": round(float(india_sub["hg/ha_yield"].mean()), 2) if len(india_sub) > 0 else None,
            # pyrefly: ignore[bad-argument-type]
            "avg_rainfall_mm": round(float(sub["average_rain_fall_mm_per_year"].mean()), 1),
            # pyrefly: ignore[bad-argument-type]
            "avg_temp_c": round(float(sub["avg_temp"].mean()), 1),
        })

    # Area options
    areas = []
    # pyrefly: ignore[not-callable]
    for area_id in sorted(df["Area"].unique().tolist()):
        area_sub = df[df["Area"] == area_id]
        label = HIGHLIGHTED_AREAS.get(area_id, f"Region #{area_id}")
        areas.append({
            "area_id": int(area_id),
            "label": label,
            # pyrefly: ignore[unnecessary-type-conversion]
            "records": int(len(area_sub)),
            "avg_rainfall_mm": round(float(area_sub["average_rain_fall_mm_per_year"].mean()), 1),
            "avg_temp_c": round(float(area_sub["avg_temp"].mean()), 1),
            "avg_pesticides_tonnes": round(float(area_sub["pesticides_tonnes"].mean()), 1),
        })

    # Preview rows
    preview = []
    for _, row in df.head(8).iterrows():
        preview.append({
            "area_id": int(row["Area"]),
            "area_label": HIGHLIGHTED_AREAS.get(int(row["Area"]), f"Region #{int(row['Area'])}"),
            "item_id": int(row["Item"]),
            "crop_name": CROP_LABELS.get(int(row["Item"]), str(row["Item"])),
            "year": int(row["Year"]),
            "hg_ha_yield": int(row["hg/ha_yield"]),
            "rainfall_mm": float(row["average_rain_fall_mm_per_year"]),
            "pesticides_tonnes": float(row["pesticides_tonnes"]),
            "avg_temp_c": float(row["avg_temp"]),
        })

    # Example prediction: India (42), Rice, paddy (4), 2014, 1200 mm, 25000 t, 27.5 C
    ex_input = pd.DataFrame([{
        "Area": 42,
        "Item": 4,
        "Year": 2014,
        "average_rain_fall_mm_per_year": 1200.0,
        "pesticides_tonnes": 25000.0,
        "avg_temp": 27.5,
    }])
    assert best_model is not None
    ex_pred = float(best_model.predict(ex_input)[0])
    print(f"Example Prediction (India, Rice paddy, 2014, 1200mm, 25000t, 27.5C): {ex_pred:.2f} hg/ha ({ex_pred/10:.2f} kg/ha, {ex_pred/10000:.2f} t/ha)")

    analytics = {
        "dataset_info": {
            "raw_rows": raw_rows,
            # pyrefly: ignore[unnecessary-type-conversion]
            "clean_rows": int(df.shape[0]),
            "duplicates_removed": duplicates_count,
            # pyrefly: ignore[unnecessary-type-conversion]
            "columns": int(df.shape[1]),
            "missing_values": int(df.isnull().sum().sum()),
            "missing_before": missing_before,
            # pyrefly: ignore[bad-argument-type]
            "year_min": int(df["Year"].min()),
            # pyrefly: ignore[bad-argument-type]
            "year_max": int(df["Year"].max()),
            # pyrefly: ignore[bad-argument-type]
            "areas_count": int(df["Area"].nunique()),
            # pyrefly: ignore[bad-argument-type]
            "crops_count": int(df["Item"].nunique()),
        },
        "best_model": {
            "algorithm": best_name,
            "r2_score": round(best_r2, 4),
            "model_size_mb": round(model_size_mb, 2),
        },
        "model_comparison": comparison,
        "feature_importance": feature_importance,
        "crop_stats": crop_stats,
        "areas": areas,
        "statistics": desc,
        "preview": preview,
    }

    with open(ANALYTICS_PATH, "w", encoding="utf-8") as f:
        json.dump(analytics, f, indent=2)
    print(f"Saved analytics metadata -> {ANALYTICS_PATH}")


if __name__ == "__main__":
    main()

