import logging
from fastapi import APIRouter, HTTPException
from app.services.weather_service import get_agri_weather

logger = logging.getLogger("fellah_ai.routers.weather")
router = APIRouter()

@router.get("/weather")
async def weather_endpoint(city: str = "meknes"):
    """
    Endpoint pour obtenir la météo agricole d'une région marocaine avec des conseils spécifiques.
    """
    try:
        weather_data = await get_agri_weather(city)
        return weather_data
    except Exception as e:
        logger.error(f"Erreur dans l'endpoint weather : {e}")
        raise HTTPException(status_code=500, detail=str(e))
