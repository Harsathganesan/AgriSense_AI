import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import get_collection
from app.services.auth_service import AuthService
from app.routes import auth, farms, nasa, soil, crops, rotation, reports, history, location, analysis, district, yield_prediction, weather, crop_tracker

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure demo user and initial data
    try:
        users_col = get_collection("users")
        demo_user = users_col.find_one({"email": "farmer@agrisense.ai"})
        if not demo_user:
            hashed_pwd = AuthService.get_password_hash("farmer123")
            users_col.insert_one({
                "_id": "user_demo_farmer",
                "name": "Kandasamy Muthusamy (முத்துசாமி)",
                "email": "farmer@agrisense.ai",
                "hashed_password": hashed_pwd,
                "language": "en",
                "phone": "+91 94431 82740",
                "district": "Thanjavur",
                "state": "Tamil Nadu",
                "priorities": {
                    "soil_regeneration": 0.35,
                    "water_conservation": 0.35,
                    "market_profitability": 0.30,
                    "risk_tolerance": "medium"
                },
                "created_at": "2026-01-10T08:00:00"
            })
            print("[AgriSense AI] Demo farmer account provisioned: farmer@agrisense.ai / farmer123")
        else:
            # Verify and heal demo user password if necessary
            if not AuthService.verify_password("farmer123", demo_user.get("hashed_password", "")):
                new_hash = AuthService.get_password_hash("farmer123")
                users_col.update_one({"email": "farmer@agrisense.ai"}, {"$set": {"hashed_password": new_hash}})
                print("[AgriSense AI] Healed demo farmer account password hash for farmer123")
    except Exception as e:
        print(f"[AgriSense AI] Lifespan demo user initialization note: {e}")
    yield
    print("[AgriSense AI] Backend shutting down.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Smart Crop Rotation & Soil Health Decision Platform powered by NASA Earth Observations",
    redirect_slashes=False,
    lifespan=lifespan
)

# CORS configuration - Allow all localhost/127.0.0.1 ports (5173, 5174, 5175, etc.) and Vercel domains
allowed_origins = [
    "https://frontend-chi-olive-vuf81ldsw2.vercel.app",
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
    "http://127.0.0.1:5175",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|https://.*\.vercel\.app)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

@app.middleware("http")
async def vercel_path_rewrite_middleware(request: Request, call_next):
    path_param = request.query_params.get("path")
    if path_param:
        clean = "/" + path_param.strip("/") if path_param.strip("/") else "/"
        request.scope["path"] = clean
        request.scope["raw_path"] = clean.encode("latin1")
    elif request.scope.get("path") in ("/api/index.py", "/api/index", "/index.py"):
        request.scope["path"] = "/"
        request.scope["raw_path"] = b"/"

    response = await call_next(request)
    return response

# Register API Routers with /api prefix
app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(farms.router, prefix=settings.API_PREFIX)
app.include_router(nasa.router, prefix=settings.API_PREFIX)
app.include_router(soil.router, prefix=settings.API_PREFIX)
app.include_router(crops.router, prefix=settings.API_PREFIX)
app.include_router(rotation.router, prefix=settings.API_PREFIX)
app.include_router(reports.router, prefix=settings.API_PREFIX)
app.include_router(history.router, prefix=settings.API_PREFIX)
app.include_router(location.router, prefix=settings.API_PREFIX)
app.include_router(analysis.router, prefix=settings.API_PREFIX)
app.include_router(district.router, prefix=settings.API_PREFIX)
app.include_router(yield_prediction.router, prefix=settings.API_PREFIX)
app.include_router(weather.router, prefix=settings.API_PREFIX)
app.include_router(crop_tracker.router, prefix=settings.API_PREFIX)

# Also register without prefix so endpoints work whether requested as /api/crops or /crops
app.include_router(auth.router)
app.include_router(farms.router)
app.include_router(nasa.router)
app.include_router(soil.router)
app.include_router(crops.router)
app.include_router(rotation.router)
app.include_router(reports.router)
app.include_router(history.router)
app.include_router(location.router)
app.include_router(analysis.router)
app.include_router(district.router)
app.include_router(yield_prediction.router)
app.include_router(weather.router)
app.include_router(crop_tracker.router)

@app.get("/")
@app.get("/api")
@app.get("/api/")
async def root():
    return {
        "platform": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "Online",
        "description": "Smart Crop Rotation & Soil Health Decision Platform",
        "api_docs": "/docs"
    }

@app.get("/health")
@app.get("/api/health")
@app.get("/api/health/")
async def health_check():
    from app.database import db_manager
    db_info = db_manager.check_connection()
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "database": db_info.get("database_type", "Active"),
        "database_connected": db_info.get("connected", False),
        "nasa_services": "Operational"
    }

@app.get("/db-status")
@app.get("/api/db-status")
@app.get("/api/db-status/")
async def db_status():
    from app.database import db_manager
    return db_manager.check_connection()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=True)

