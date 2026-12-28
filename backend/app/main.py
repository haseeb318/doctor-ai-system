"""FastAPI application entry point."""

import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.health import router as health_router

load_dotenv()

app = FastAPI(
    title=os.getenv(
        "APP_NAME",
        "AI-Powered Doctor's Note Taker & Prescription System",
    ),
    version="0.1.0",
    description="Backend API for AI-assisted clinical documentation and prescription drafting.",
)

frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
