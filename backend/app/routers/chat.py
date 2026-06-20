import json
import logging
from typing import List, Optional
from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from pydantic import BaseModel

from app.services.llm_service import generate_response, analyze_crop_image, classify_image_nature
from app.services.rag_service import query_knowledge_base

logger = logging.getLogger("fellah_ai.routers.chat")
router = APIRouter()

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    question: str
    history: Optional[List[Message]] = []

@router.post("/chat")
async def chat_endpoint(request: ChatRequest):
    """
    Endpoint de chat principal combinant RAG et LLM.
    """
    try:
        logger.info(f"Question reçue : {request.question}")
        
        # 1. Recherche contextuelle dans la base de connaissances (RAG)
        context = query_knowledge_base(request.question, n_results=3)
        
        # 2. Convertir les objets Pydantic de l'historique en dictionnaires simples
        history_dicts = []
        if request.history:
            history_dicts = [{"role": msg.role, "content": msg.content} for msg in request.history]
            
        # 3. Appel de Gemini avec le contexte RAG et l'historique
        response_text = await generate_response(
            prompt=request.question,
            context=context,
            chat_history=history_dicts
        )
        
        return {
            "response": response_text,
            "has_context": bool(context)
        }
        
    except Exception as e:
        logger.error(f"Erreur dans l'endpoint chat : {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/chat/vision")
async def chat_vision_endpoint(
    file: UploadFile = File(...),
    prompt: Optional[str] = Form(None)
):
    """
    Endpoint multimodal pour diagnostiquer l'image d'une plante après validation de sa nature.
    """
    try:
        logger.info(f"Image reçue pour diagnostic : {file.filename}")
        
        # Validation du type de fichier
        if not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Le fichier téléversé doit être une image.")
            
        image_bytes = await file.read()
        
        # 1. Analyser d'abord la nature de l'image (classification de sécurité)
        nature_result = await classify_image_nature(
            image_bytes=image_bytes,
            mime_type=file.content_type
        )
        logger.info(f"Nature de l'image détectée : {nature_result}")
        
        # 2. Rejeter si l'image n'est pas d'origine agricole
        if not nature_result.get("is_agricultural", True):
            return {
                "status": "error",
                "error_code": "non_agricultural_image",
                "message": "Désolé, cette image ne semble pas concerner une plante, une culture ou un ravageur agricole.",
                "nature": nature_result
            }
            
        # 3. Si l'image est valide, lancer le diagnostic phytosanitaire
        response_text = await analyze_crop_image(
            image_bytes=image_bytes,
            mime_type=file.content_type,
            user_prompt=prompt
        )
        
        return {
            "status": "success",
            "response": response_text,
            "nature": nature_result
        }
        
    except Exception as e:
        logger.error(f"Erreur dans l'endpoint chat/vision : {e}")
        raise HTTPException(status_code=500, detail=str(e))

