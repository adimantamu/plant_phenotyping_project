# main.py (FastAPI app entrypoint)

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api import plant_analysis_api, upload_api

# 🔧 New imports for DB setup
from backend.db.models import Base
from backend.db.database import engine

# Enable debug-level logging
logging.basicConfig(level=logging.DEBUG)

# Initialize app
app = FastAPI(title="Plant Analysis Backend")

# ✅ Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # or restrict to ["http://localhost:8080"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🔧 Create database tables
Base.metadata.create_all(bind=engine)

# Health and root endpoints for container healthcheck
@app.get("/")
async def root():
    return {"status": "ok"}

@app.get("/health")
async def health():
    return {"status": "ok"}

# Register routes
app.include_router(plant_analysis_api.router, prefix="/api")
app.include_router(upload_api.router, prefix="/api")
