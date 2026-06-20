import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import chat, weather

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("fellah_ai.main")

app = FastAPI(
    title=settings.APP_NAME,
    description="Chatbot Agricole Marocain Intelligent avec RAG, Vision et Agrométéo",
    version="1.0.0"
)

# Configuration CORS pour permettre le développement local
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routes API
app.include_router(chat.router, prefix=settings.API_V1_STR, tags=["Chat"])
app.include_router(weather.router, prefix=settings.API_V1_STR, tags=["Météo"])

# Servir le Frontend en tant que fichiers statiques
frontend_dir = os.path.join(settings.PROJECT_ROOT, "frontend")
if os.path.exists(frontend_dir):
    logger.info(f"Montage du frontend depuis : {frontend_dir}")
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
else:
    logger.warning(f"Répertoire frontend non trouvé à l'emplacement : {frontend_dir}")

@app.get("/health")
async def health_check():
    return {"status": "healthy", "project": settings.APP_NAME}
