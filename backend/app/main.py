"""FastAPI application entry point."""

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.auth import router as auth_router
from app.routes.clinical_notes import router as clinical_notes_router
from app.routes.consultations import router as consultations_router
from app.routes.dashboard import router as dashboard_router
from app.routes.health import router as health_router
from app.routes.medical_extractions import (
    consultation_router as medical_extraction_consultation_router,
    extraction_router as medical_extraction_router,
)
from app.routes.patients import router as patients_router
from app.routes.prescriptions import (
    consultation_router as prescription_consultation_router,
    router as prescriptions_router,
)
from app.routes.recordings import router as recordings_router
from app.routes.soap_notes import router as soap_notes_router
from app.routes.transcripts import router as transcripts_router
from app.routes.users import router as users_router

load_dotenv()

app = FastAPI(
    title=os.getenv(
        "APP_NAME",
        "AI-Powered Doctor's Note Taker & Prescription System",
    ),
    version="0.4.0",
    description="Backend API for AI-assisted clinical documentation and prescription drafting.",
)

frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
app_env = os.getenv("APP_ENV", "development").lower()

# Allow configured frontend origins (comma-separated in FRONTEND_URL if multiple)
allowed_origins = [origin.strip() for origin in frontend_url.split(",") if origin.strip()]
if app_env == "development":
    for dev_origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        if dev_origin not in allowed_origins:
            allowed_origins.append(dev_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(patients_router)
app.include_router(consultations_router)
app.include_router(medical_extraction_consultation_router)
app.include_router(medical_extraction_router)
app.include_router(recordings_router)
app.include_router(transcripts_router)
app.include_router(clinical_notes_router)
app.include_router(soap_notes_router)
app.include_router(prescriptions_router)
app.include_router(prescription_consultation_router)
app.include_router(dashboard_router)
