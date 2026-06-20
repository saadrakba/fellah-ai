import logging
import httpx
from datetime import datetime
from app.config import settings

logger = logging.getLogger("fellah_ai.weather_service")

# Régions agricoles marocaines prédéfinies
REGIONS = {
    "agadir": {
        "name": "Agadir (Souss-Massa)",
        "lat": 30.4183,
        "lon": -9.5981,
        "main_crops": "Maraîchage (tomates), Agrumes, Arganier",
        "soil": "Sableux à sablo-limoneux"
    },
    "meknes": {
        "name": "Meknès (Saïss)",
        "lat": 33.8965,
        "lon": -5.5487,
        "main_crops": "Olivier, Céréales, Arboriculture fruitière, Vigne",
        "soil": "Argilo-limoneux (Tirs)"
    },
    "kenitra": {
        "name": "Kénitra (Gharb)",
        "lat": 34.2610,
        "lon": -6.5802,
        "main_crops": "Fruits rouges (fraises), Riz, Betterave sucrière, Céréales",
        "soil": "Limoneux lourd (Gharb)"
    },
    "marrakech": {
        "name": "Marrakech (Haouz)",
        "lat": 31.6295,
        "lon": -7.9811,
        "main_crops": "Olivier, Céréales, Palmier dattier",
        "soil": "Sableux à argileux"
    },
    "berkane": {
        "name": "Berkane (Moulouya)",
        "lat": 34.9200,
        "lon": -2.3200,
        "main_crops": "Agrumes (clémentines), Maraîchage, Pomme de terre",
        "soil": "Limon-argileux fertile"
    },
    "beni_mellal": {
        "name": "Béni Mellal (Tadla)",
        "lat": 32.3373,
        "lon": -6.3498,
        "main_crops": "Olivier, Agrumes, Betterave sucrière, Cultures fourragères",
        "soil": "Argileux fertile"
    }
}

def get_fallback_weather(city_key: str) -> dict:
    """
    Génère des données météo simulées réalistes selon la saison si l'API n'est pas disponible.
    """
    city_info = REGIONS.get(city_key, REGIONS["meknes"])
    month = datetime.now().month
    
    # Simuler température et pluie selon la région et le mois
    if city_key == "agadir":
        temp = 22 if month in [5, 6, 7, 8, 9, 10] else 16
        humidity = 70
        wind = 15
        condition = "Ensoleillé"
        rain_prob = 5
    elif city_key == "marrakech":
        temp = 32 if month in [6, 7, 8, 9] else (20 if month in [4, 5, 10] else 14)
        humidity = 35
        wind = 10
        condition = "Dégagé"
        rain_prob = 0
    else: # Meknès, Kenitra, Berkane, Beni Mellal
        temp = 26 if month in [6, 7, 8, 9] else (18 if month in [4, 5, 10] else 12)
        humidity = 55
        wind = 12
        condition = "Partiellement Nuageux"
        rain_prob = 15

    # Conseils agrométéorologiques personnalisés
    advice = generate_agri_advice(city_key, temp, humidity, wind, rain_prob)
    
    return {
        "city_name": city_info["name"],
        "temp": temp,
        "humidity": humidity,
        "wind_speed": wind,
        "condition": condition,
        "rain_prob": rain_prob,
        "main_crops": city_info["main_crops"],
        "soil_type": city_info["soil"],
        "advice": advice,
        "simulated": True
    }

def generate_agri_advice(city_key: str, temp: float, humidity: int, wind: float, rain_prob: float) -> list[str]:
    """
    Génère des conseils agrométéo selon la météo et la culture de la région.
    """
    advice = []
    city_info = REGIONS.get(city_key)
    
    # 1. Conseils d'irrigation
    if temp > 30:
        advice.append("⚠️ Fortes chaleurs : Augmentez la fréquence d'irrigation goutte-à-goutte. Irriguez tôt le matin ou tard le soir pour réduire l'évapotranspiration.")
    elif temp < 5:
        advice.append("❄️ Risque de gelée blanche : Protégez les jeunes plants de maraîchage avec des voiles de forçage.")
    else:
        advice.append("💧 Irrigation : Maintien du programme d'arrosage standard régulé.")
        
    # 2. Conseils traitements
    if wind > 20:
        advice.append("💨 Vent fort : Reportez les pulvérisations de traitements phytosanitaires ou d'engrais foliaires pour éviter la dérive.")
    elif rain_prob > 60:
        advice.append("🌧️ Pluie prévue : Évitez de pulvériser des fongicides ou insecticides systémiques qui risquent d'être lessivés. Profitez-en pour fertiliser le sol si nécessaire.")
        
    # 3. Conseil spécifique aux cultures de la région
    if city_key == "agadir":
        advice.append("🍅 Tomates / Souss : Surveillez l'apparition du mildiou et de la mineuse de la tomate (Tuta absoluta) sous abris si l'humidité dépasse 70%.")
    elif city_key == "meknes":
        advice.append("🫒 Olivier / Saïss : Période idéale pour surveiller la mouche de l'olive et appliquer du cuivre préventif si des pluies sont annoncées.")
    elif city_key == "kenitra":
        advice.append("🍓 Fraises / Gharb : Assurez un bon drainage des buttes pour éviter la pourriture grise (Botrytis) due à l'humidité.")
    elif city_key == "marrakech":
        advice.append("🌾 Haouz : Stress hydrique élevé. Priorisez l'eau pour les oliveraies en phase critique (floraison/nouaison) et limitez l'évaporation du sol (paillage).")
        
    return advice

async def get_agri_weather(city_key: str) -> dict:
    """
    Récupère la météo en temps réel (si API configurée) ou simulée pour une région agricole.
    """
    if city_key not in REGIONS:
        city_key = "meknes" # Ville agricole par défaut
        
    city_info = REGIONS[city_key]
    
    # Si la clé API météo est présente, on interroge OpenWeatherMap
    if settings.WEATHER_API_KEY:
        try:
            url = f"https://api.openweathermap.org/data/2.5/weather?lat={city_info['lat']}&lon={city_info['lon']}&units=metric&lang=fr&appid={settings.WEATHER_API_KEY}"
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=5.0)
                if response.status_code == 200:
                    data = response.json()
                    temp = data["main"]["temp"]
                    humidity = data["main"]["humidity"]
                    wind = data["wind"]["speed"] * 3.6 # m/s en km/h
                    condition = data["weather"][0]["description"].capitalize()
                    
                    # Simulation probabilité pluie si absent
                    rain_prob = 80 if "pluie" in condition.lower() or "averses" in condition.lower() else 10
                    
                    advice = generate_agri_advice(city_key, temp, humidity, wind, rain_prob)
                    
                    return {
                        "city_name": city_info["name"],
                        "temp": round(temp, 1),
                        "humidity": humidity,
                        "wind_speed": round(wind, 1),
                        "condition": condition,
                        "rain_prob": rain_prob,
                        "main_crops": city_info["main_crops"],
                        "soil_type": city_info["soil"],
                        "advice": advice,
                        "simulated": False
                    }
        except Exception as e:
            logger.error(f"Erreur d'appel API météo : {e}. Fallback vers simulation.")
            
    # Simulation fallback par défaut
    return get_fallback_weather(city_key)
