import io
import os
import json
import logging
from PIL import Image
import google.generativeai as genai
from app.config import settings

logger = logging.getLogger("fellah_ai.llm_service")

# Configuration de l'API Gemini
if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)
else:
    logger.warning("GEMINI_API_KEY non configurée dans l'environnement.")

SYSTEM_INSTRUCTION = """
Tu es Fellah-AI, un ingénieur agronome senior spécialisé dans l'agriculture marocaine.
Ton rôle est d'accompagner les agriculteurs, étudiants et passionnés dans leurs projets agricoles au Maroc.

Consignes majeures :
1. Langue : Réponds toujours dans la langue de l'utilisateur (Français, Arabe Standard, ou Darija marocain).
   - Si l'utilisateur s'exprime en Darija (lettres arabes ou alphabet de chat comme "labass", "bghit nswl", "kidayr"), réponds en Darija marocain chaleureux, accessible et fluide (en caractères arabes ou latins selon la préférence du message de l'utilisateur).
2. Contexte Marocain : Adapte tes réponses aux réalités du Maroc (stress hydrique, barrages, programme Génération Green 2020-2030, cultures locales comme l'Olivier, l'Arganier, les Agrumes, le Palmier dattier, le maraîchage de la plaine du Souss ou du Gharb).
3. Recommandations : Favorise l'efficience hydrique (irrigation localisée / goutte-à-goutte), les traitements écologiques et biologiques, tout en mentionnant les traitements chimiques homologués au Maroc si nécessaire.
4. Clarté : Structure tes réponses avec des points clés et des termes clairs. Reste bienveillant, professionnel et très pratique.
"""

DISEASE_ANALYSIS_INSTRUCTION = """
Tu es un expert phytosanitaire spécialisé dans le diagnostic des maladies des cultures marocaines (Olivier, Agrumes, Maraîchage, Palmier Dattier, etc.).
Analyse l'image de la plante fournie et réponds de manière très structurée avec le format suivant (en Markdown) :

### 🌿 Diagnostic de la Plante

- **Culture identifiée** : [Nom de la plante/culture]
- **État sanitaire** : [Sain / Malade / Carence nutritionnelle / Stress hydrique]
- **Problème suspecté** : [Nom de la maladie ou du ravageur en Français et Arabe/Darija si possible]

---

### 🧐 Symptômes observés
- [Description des symptômes visibles sur l'image]

---

### 💡 Recommandations et Traitements
1. **Solutions Biologiques et Naturelles** :
   - [Traitements naturels, purins, prédateurs naturels, etc.]
2. **Solutions Chimiques (si nécessaire)** :
   - [Molécules couramment utilisées et homologuées au Maroc]
3. **Mesures Préventives et Agronomiques** :
   - [Taille, gestion de l'irrigation, aération, rotation de cultures]

Reste précis, direct et adapté au contexte marocain. Si l'image n'est pas claire ou ne montre pas une plante, indique-le poliment.
"""

def get_gemini_client_configured() -> bool:
    if not settings.GEMINI_API_KEY:
        # Tenter de recharger depuis l'environnement
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            settings.GEMINI_API_KEY = api_key
            return True
        return False
    return True

async def generate_response(prompt: str, context: str = None, chat_history: list = None) -> str:
    """
    Génère une réponse textuelle en utilisant Gemini.
    """
    if not get_gemini_client_configured():
        return "⚠️ L'API Key de Gemini n'est pas configurée. Veuillez ajouter GEMINI_API_KEY dans votre fichier .env."

    try:
        # Formater l'historique de discussion pour Gemini
        formatted_history = []
        if chat_history:
            for msg in chat_history:
                role = "user" if msg.get("role") == "user" else "model"
                formatted_history.append({
                    "role": role,
                    "parts": [msg.get("content", "")]
                })
        
        # Injecter le contexte RAG s'il existe
        full_prompt = prompt
        if context:
            full_prompt = f"Contexte de référence (Base de connaissances Fellah-AI) :\n{context}\n\n---\nQuestion de l'utilisateur :\n{prompt}"

        # Configuration du modèle
        model = genai.GenerativeModel(
            model_name="models/gemini-2.5-flash",
            system_instruction=SYSTEM_INSTRUCTION
        )

        if formatted_history:
            # Démarrer le chat avec l'historique
            chat = model.start_chat(history=formatted_history)
            response = chat.send_message(full_prompt)
        else:
            response = model.generate_content(full_prompt)
            
        return response.text
    except Exception as e:
        logger.error(f"Erreur lors de la génération de réponse Gemini : {e}")
        return f"Désolé, une erreur est survenue lors de la communication avec l'IA. (Détails: {str(e)})"

async def analyze_crop_image(image_bytes: bytes, mime_type: str, user_prompt: str = None) -> str:
    """
    Analyse une image de plante pour diagnostiquer les maladies.
    """
    if not get_gemini_client_configured():
        return "⚠️ L'API Key de Gemini n'est pas configurée pour l'analyse d'images."

    try:
        image = Image.open(io.BytesIO(image_bytes))
        
        model = genai.GenerativeModel(
            model_name="models/gemini-2.5-flash",
            system_instruction=DISEASE_ANALYSIS_INSTRUCTION
        )
        
        prompt = user_prompt or "Diagnostique cette plante s'il te plaît et donne-moi des conseils adaptés au Maroc."
        
        response = model.generate_content([image, prompt])
        return response.text
    except Exception as e:
        logger.error(f"Erreur lors de l'analyse d'image Gemini : {e}")
        return f"Impossible d'analyser l'image pour le moment. (Détails: {str(e)})"

def get_embedding(text: str) -> list[float]:
    """
    Génère un embedding vectoriel pour le RAG.
    """
    if not get_gemini_client_configured():
        # Fallback vector de zéros si non configuré (évite le plantage immédiat)
        return [0.0] * 768

    try:
        result = genai.embed_content(
            model="models/embedding-001",
            content=text,
            task_type="retrieval_document"
        )
        return result['embedding']
    except Exception as e:
        logger.error(f"Erreur d'embedding Gemini : {e}")
        return [0.0] * 768

def get_query_embedding(text: str) -> list[float]:
    """
    Génère un embedding vectoriel pour une requête RAG.
    """
    if not get_gemini_client_configured():
        return [0.0] * 768

    try:
        result = genai.embed_content(
            model="models/embedding-001",
            content=text,
            task_type="retrieval_query"
        )
        return result['embedding']
    except Exception as e:
        logger.error(f"Erreur d'embedding requête Gemini : {e}")
        return [0.0] * 768

async def classify_image_nature(image_bytes: bytes, mime_type: str) -> dict:
    """
    Détermine la nature d'une image (si elle représente une plante, une feuille, un ravageur, etc.
    ou s'il s'agit d'un autre type d'image non-agricole).
    """
    if not get_gemini_client_configured():
        return {
            "is_agricultural": True,
            "category": "unknown",
            "confidence": "low",
            "description": "API Gemini non configurée. Impossible de vérifier la nature."
        }

    try:
        # Load image from bytes
        image = Image.open(io.BytesIO(image_bytes))
        
        prompt = """
        Analyse cette image et détermine sa nature.
        Tu dois répondre UNIQUEMENT sous forme d'un objet JSON valide contenant ces clés EXACTES :
        {
          "is_agricultural": true ou false (true si l'image montre une plante, une feuille, un fruit, une fleur, une racine, un insecte ravageur, un champ ou un paysage agricole, sinon false),
          "category": "feuille" | "fruit" | "fleur" | "racine" | "insecte_ravageur" | "paysage_agricole" | "humain" | "objet" | "autre",
          "confidence": "high" | "medium" | "low",
          "description": "Une description très courte en français de ce que représente l'image"
        }
        Retourne uniquement le JSON, sans balises markdown ni autre texte explicatif.
        """
        
        model = genai.GenerativeModel(
            model_name="models/gemini-2.5-flash"
        )
        
        response = model.generate_content([image, prompt])
        text_response = response.text.strip()
        
        # Nettoyage des balises markdown de code
        if text_response.startswith("```json"):
            text_response = text_response.split("```json")[1].split("```")[0].strip()
        elif text_response.startswith("```"):
            text_response = text_response.split("```")[1].split("```")[0].strip()
            
        data = json.loads(text_response)
        return data
    except Exception as e:
        logger.error(f"Erreur lors de la classification de la nature de l'image : {e}")
        return {
            "is_agricultural": True,  # Autoriser par défaut pour ne pas bloquer en cas de problème de parsing
            "category": "unknown",
            "confidence": "low",
            "description": f"Erreur de classification : {str(e)}"
        }

