"""
Application principale FastAPI
"""

import sys
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_db
from app.routers import whatsapp, bridge, files
from app.scheduler import start_scheduler, stop_scheduler

# Fix Windows console encoding — sans ça les emojis font crasher le logging
if sys.platform == "win32":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Loyer Bot API v2",
    description="Bot WhatsApp IA pour gestion locative automatisée",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclure les routers
app.include_router(whatsapp.router)
app.include_router(bridge.router)
app.include_router(files.router)


@app.on_event("startup")
async def startup_event():
    logger.info("🚀 Démarrage de Loyer Bot v2")
    logger.info("🏗️ Architecture modulaire avec Agent IA et Tool Calling")
    try:
        init_db()
        logger.info("✅ Base de données initialisée")
    except Exception as e:
        logger.error(f"❌ Erreur DB: {e}")
        raise
    try:
        start_scheduler()
    except Exception as e:
        logger.error(f"❌ Erreur scheduler: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    stop_scheduler()
    logger.info("👋 Arrêt de Loyer Bot v2")


@app.get("/")
async def root():
    return {
        "message": "Loyer Bot API v2",
        "status": "running ✅",
        "version": "2.0.0",
        "features": [
            "Agent IA avec Tool Calling",
            "Gestion admin des bailleurs",
            "Notifications automatiques",
            "Architecture modulaire",
            "Open Banking Bridge API (detection auto paiements)"
        ]
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "2.0.0"}
