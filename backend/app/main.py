from contextlib import asynccontextmanager
from pathlib import Path
import sys

# Ensure repo root (for `ml` package) is importable regardless of working directory
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, engine, get_db
from app.api.routes import (
    admissions,
    analytics,
    auth,
    dashboard,
    discharges,
    facility,
    housekeeping,
    notifications,
    patients,
    predictions,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure schema exists and demo seed data is initialized on fresh deployments
    try:
        inspector = inspect(engine)
        if not inspector.has_table("users"):
            Base.metadata.create_all(bind=engine)
            from database.seed.seed_data import seed_database

            seed_database()
    except Exception:
        pass
    yield


app = FastAPI(
    title="BedFlow AI - Intelligent Patient Bed Turnover Prediction System",
    version="1.0.0",
    description=(
        "Hospital operations, bed turnover prediction, availability forecasting, "
        "discharge coordination, and housekeeping management API."
    ),
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(facility.router, prefix=API_PREFIX)
app.include_router(patients.router, prefix=API_PREFIX)
app.include_router(admissions.router, prefix=API_PREFIX)
app.include_router(discharges.router, prefix=API_PREFIX)
app.include_router(housekeeping.router, prefix=API_PREFIX)
app.include_router(predictions.router, prefix=API_PREFIX)
app.include_router(analytics.router, prefix=API_PREFIX)
app.include_router(notifications.router, prefix=API_PREFIX)


@app.get("/api/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "database": "sqlite" if settings.is_sqlite else "neon_postgres",
        "neon_branch": settings.NEON_BRANCH,
    }
