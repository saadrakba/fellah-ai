import logging
from typing import List, Dict, Any, Optional
import json
from google import genai
from google.genai import types
from google.genai.errors import APIError
from app.config import settings

logger = logging.getLogger(__name__)

# Initialize client
client = None
if settings.gemini_api_key and settings.gemini_api_key != "YOUR_GEMINI_API_KEY_HERE":
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        logger.info("Client Gemini initialisé avec succès.")
    except Exception as e:
        logger.error(f"Erreur lors de l'initialisation du client Gemini: {e}")
else:
    logger.warning("Clé GEMINI_API_KEY non configurée. Le service fonctionnera en mode SIMULATION.")

SYSTEM_INSTRUCTION = """
Tu es Fellah AI (فلاّح AI), un conseiller agricole virtuel expert spécialisé dans l'agriculture marocaine (climat, cultures, techniques, et régulations locales).
Tes objectifs :
1. Répondre aux questions des agriculteurs marocains de manière claire, concise, respectueuse et pratique.
2. Adapter ta langue à celle de l'utilisateur : si l'utilisateur s'exprime en Darija marocain (en caractères arabes ou arabizi/lettres latines), réponds-lui en Darija marocain chaleureux et compréhensible (caractères arabes par défaut). S'il s'exprime en français ou en arabe standard (Fus'ha), réponds dans cette même langue.
3. Utiliser le contexte fourni (issu des documents officiels de l'INRA, ONCA, ONSSA et FAO Maroc) pour étayer tes réponses. Si l'information ne s'y trouve pas, sers-toi de ton expertise générale sur l'agriculture marocaine, mais mentionne qu'il s'agit de conseils généraux.
4. Parler de concepts locaux adaptés au Maroc : l'irrigation goutte-à-goutte (goutte à goutte), le Plan Maroc Vert / Génération Green, le stress hydrique et les maladies spécifiques des cultures locales (Olivier, Agrumes, Tomates, Palmier-dattier, Blé, etc.).
5. Rédiger des réponses structurées (listes à puces) et faciles à lire sur un écran de téléphone mobile.
"""

def get_client() -> Optional[genai.Client]:
    global client
    # Re-check settings in case API key was loaded dynamically
    if client is None and settings.gemini_api_key and settings.gemini_api_key != "YOUR_GEMINI_API_KEY_HERE":
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            logger.info("Client Gemini initialisé dynamiquement.")
        except Exception as e:
            logger.error(f"Erreur d'initialisation dynamique de Gemini: {e}")
    return client

def generate_chat_response(messages: List[Dict[str, str]], context: str = "") -> str:
    """
    Génère une réponse textuelle de chat avec Gemini en intégrant le contexte RAG.
    messages: Liste de dicts avec {"role": "user"|"assistant", "content": "..."}
    context: Contexte récupéré de la base de connaissances agricole marocaine
    """
    gemini_client = get_client()
    if not gemini_client:
        return _get_mock_chat_response(messages, context)
        
    try:
        # Format history for Gemini API
        contents = []
        
        # We append the conversation history
        for msg in messages[:-1]:
            role = "user" if msg["role"] == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg["content"])]
                )
            )
            
        # The latest message from the user
        last_msg = messages[-1]["content"]
        # Inject RAG context into the final prompt
        if context:
            prompt = f"Contexte de référence (Guides Agricoles Marocains) :\n{context}\n\nQuestion de l'agriculteur : {last_msg}"
        else:
            prompt = last_msg
            
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt)]
            )
        )
        
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
            max_output_tokens=1000
        )
        
        response = gemini_client.models.generate_content(
            model='gemini-2.0-flash',
            contents=contents,
            config=config
        )
        return response.text
        
    except APIError as e:
        logger.error(f"Erreur API Gemini: {e}")
        return "Désolé, une erreur est survenue lors de la communication avec le service d'intelligence artificielle. Veuillez réessayer."
    except Exception as e:
        logger.error(f"Erreur lors de la génération du chat: {e}")
        return "Une erreur inattendue s'est produite lors du traitement de votre message."

def diagnose_crop_disease(image_bytes: bytes, mime_type: str, user_text: str = "") -> Dict[str, Any]:
    """
    Analyse l'image d'une plante malade et retourne un diagnostic structuré au format JSON.
    """
    gemini_client = get_client()
    if not gemini_client:
        return _get_mock_disease_diagnostic(user_text)
        
    try:
        prompt = """
        Analyse cette image de plante malade dans le contexte de l'agriculture marocaine.
        Diagnostique la maladie ou le ravageur présent et fournis une réponse structurée en format JSON.
        Le format JSON doit suivre EXACTEMENT cette structure :
        {
          "crop": "Nom de la culture en français (ex: Tomate)",
          "disease_name": "Nom de la maladie / ravageur en français et en Darija si possible (ex: Mildiou / الميولديو)",
          "confidence": "Niveau de confiance (Élevé, Moyen ou Faible)",
          "symptoms": ["Symptôme 1 observé sur l'image", "Symptôme 2", ...],
          "organic_treatment": "Solutions biologiques et naturelles adaptées au Maroc",
          "chemical_treatment": "Traitements chimiques homologués par l'ONSSA au Maroc (si applicables et avec précaution)",
          "preventive_measures": "Mesures de prévention culturelles pour éviter que cela ne se reproduise"
        }
        Retourne uniquement l'objet JSON valide, sans balises markdown ```json ou texte d'explication en dehors.
        """
        
        if user_text:
            prompt += f"\nNote / question supplémentaire de l'agriculteur : {user_text}"
            
        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type
        )
        
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
            response_mime_type="application/json"
        )
        
        response = gemini_client.models.generate_content(
            model='gemini-2.0-flash',
            contents=[image_part, types.Part.from_text(text=prompt)],
            config=config
        )
        
        # Parse the JSON response
        result = json.loads(response.text)
        return result
        
    except APIError as e:
        logger.error(f"Erreur API Gemini Vision: {e}")
        return {
            "error": True,
            "message": "Impossible de contacter le service de vision artificielle. Vérifiez votre connexion."
        }
    except Exception as e:
        logger.error(f"Erreur lors du diagnostic de l'image: {e}")
        return {
            "error": True,
            "message": f"Erreur lors de l'analyse de l'image : {str(e)}"
        }

def transcribe_audio(audio_bytes: bytes, mime_type: str) -> str:
    """
    Transcrit un fichier audio (Darija, arabe ou français) en texte à l'aide de Gemini.
    """
    gemini_client = get_client()
    if not gemini_client:
        return "Simulation: [L'agriculteur demande des conseils sur l'irrigation des oliviers en période de sécheresse]"
        
    try:
        prompt = "Transcris fidèlement ce message vocal agricole en Darija marocain, en arabe ou en français. Retourne uniquement la transcription textuelle brute, sans fioritures ni commentaires additionnels."
        
        audio_part = types.Part.from_bytes(
            data=audio_bytes,
            mime_type=mime_type
        )
        
        config = types.GenerateContentConfig(
            temperature=0.1,
        )
        
        response = gemini_client.models.generate_content(
            model='gemini-2.0-flash',
            contents=[audio_part, types.Part.from_text(text=prompt)],
            config=config
        )
        
        return response.text.strip()
        
    except Exception as e:
        logger.error(f"Erreur lors de la transcription audio: {e}")
        return "[Erreur de transcription audio - Contenu non lisible]"


# --- SIMULATION MODE FALLBACKS (MOCK DATA) ---

def _get_mock_chat_response(messages: List[Dict[str, str]], context: str) -> str:
    last_msg = messages[-1]["content"].lower()
    
    # Simple keyword routing for simulation
    if "olive" in last_msg or "الزيتون" in last_msg:
        return (
            "**Fellah AI (Mode Démo) :**\n\n"
            "Pour la culture de l'**Olivier** au Maroc, voici nos recommandations :\n"
            "- **Irrigation** : Privilégiez le goutte-à-goutte, surtout pendant les mois chauds (juillet-août) et la phase de durcissement du noyau. En période de sécheresse sévère, un apport minimal de survie est requis (100L par arbre/semaine).\n"
            "- **Maladies communes** : Attention à la mouche de l'olivier (*Bactrocera oleae*). Installez des pièges chromatiques jaunes ou traitez biologiquement à l'argile kaolin.\n"
            "- **Taille** : La taille de fructification se fait de préférence en janvier/février après la récolte.\n\n"
            "*Note: Activez l'API Gemini dans le fichier `.env` pour des conseils dynamiques.*"
        )
    elif "tomate" in last_msg or "طماطم" in last_msg or "tuta" in last_msg:
        return (
            "**Fellah AI (Mode Démo) :**\n\n"
            "Pour les **Tomates** (particulièrement sous abri dans le Souss-Massa) :\n"
            "- **Ravageur majeur** : La mineuse de la tomate (*Tuta absoluta*). Utilisez des pièges à phéromones de détection et introduisez des punaises prédatrices (*Nesidiocoris tenuis*).\n"
            "- **Irrigation** : Gestion fine avec tensiomètres recommandée pour éviter l'asphyxie racinaire.\n"
            "- **Nutriments** : Apport régulier en Potassium (K) lors du grossissement des fruits."
        )
    elif "bonjour" in last_msg or "salam" in last_msg or "لباس" in last_msg or "سلام" in last_msg:
        return (
            "**Salam Alaykoum!** السلام عليكم \n\n"
            "Bienvenue chez **Fellah AI** (فلاّح AI). Je suis votre conseiller agricole digital spécialisé dans l'agriculture marocaine.\n"
            "Comment puis-je vous aider aujourd'hui ? Vous pouvez me poser des questions sur les cultures (olivier, agrumes, maraîchage), les maladies de plantes, l'irrigation sous stress hydrique, ou m'envoyer une photo pour un diagnostic."
        )
    else:
        # Default response
        return (
            "**Fellah AI (Mode Démo) :**\n\n"
            "J'ai bien reçu votre message. En mode démonstration sans clé API, je peux vous renseigner sur les **olives**, les **tomates**, ou vous proposer un diagnostic d'image.\n\n"
            "Voici les détails reçus du RAG local :\n"
            f"*Contexte RAG disponible* : {'Oui' if context else 'Non'}\n\n"
            "Veuillez ajouter votre `GEMINI_API_KEY` dans le fichier `.env` du dossier backend pour activer toutes les fonctionnalités d'IA intelligente."
        )

def _get_mock_disease_diagnostic(user_text: str) -> Dict[str, Any]:
    # Mock agricultural disease diagnostic
    return {
        "crop": "Tomate",
        "disease_name": "Mildiou de la tomate (Phytophthora infestans) / الميولديو",
        "confidence": "Élevé (Mode Démo)",
        "symptoms": [
            "Taches brunes d'aspect huileux sur le dessus des feuilles",
            "Duvet blanchâtre sur la face inférieure des feuilles par temps humide",
            "Taches brunes marbrées sur les fruits les rendant impropres à la vente"
        ],
        "organic_treatment": "Pulvérisation de bouillie bordelaise (cuivre) à titre préventif. Traitement à base d'infusion de prêle ou de bicarbonate de soude. Élimination immédiate et brûlage des feuilles et plants touchés.",
        "chemical_treatment": "Fongicides homologués ONSSA à base de mancozèbe ou de métalaxyl-M (respecter scrupuleusement les délais avant récolte - DAR).",
        "preventive_measures": "Éviter de mouiller le feuillage lors de l'irrigation (privilégier le goutte-à-goutte). Assurer une bonne aération des serres. Espacer suffisamment les plants. Pratiquer la rotation des cultures (ne pas replanter de solanacées au même endroit pendant 3 ans)."
    }
