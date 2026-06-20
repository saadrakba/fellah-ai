import os
import json
import logging
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlmodel import Session, select
from datetime import datetime

from app.database import get_session
from app.models.db import ChatSession, Message
from app.schemas.chat import (
    SessionResponse, 
    SessionDetailResponse, 
    MessageResponse, 
    SeedResponse
)
from app.services import gemini, rag

logger = logging.getLogger(__name__)

router = APIRouter()

# Répertoires de stockage des médias statiques
UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
    "static", "uploads"
)
AUDIO_DIR = os.path.join(UPLOAD_DIR, "audio")
IMAGE_DIR = os.path.join(UPLOAD_DIR, "images")

# S'assurer que les répertoires existent
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(IMAGE_DIR, exist_ok=True)

@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(db: Session = Depends(get_session)):
    """Crée une nouvelle session de chat."""
    session = ChatSession(title="Nouvelle discussion")
    db.add(session)
    db.commit()
    db.refresh(session)
    logger.info(f"Session de chat créée : {session.id}")
    return session

@router.get("/sessions", response_model=List[SessionResponse])
def list_sessions(db: Session = Depends(get_session)):
    """Liste toutes les sessions de chat triées par date de mise à jour décroissante."""
    statement = select(ChatSession).order_by(ChatSession.updated_at.desc())
    sessions = db.exec(statement).all()
    return sessions

@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
def get_session_detail(session_id: str, db: Session = Depends(get_session)):
    """Récupère le détail d'une session et l'historique complet de ses messages."""
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable")
    
    # Parser les diagnostics JSON des messages avant de les envoyer
    formatted_messages = []
    for msg in session.messages:
        diag = None
        if msg.disease_diagnostic:
            try:
                diag = json.loads(msg.disease_diagnostic)
            except Exception:
                logger.error(f"Erreur de décodage du diagnostic pour le message {msg.id}")
        
        # Ajuster les chemins relatifs pour le frontend
        audio_url = None
        if msg.audio_path:
            audio_url = f"/static/uploads/audio/{os.path.basename(msg.audio_path)}"
            
        image_url = None
        if msg.image_path:
            image_url = f"/static/uploads/images/{os.path.basename(msg.image_path)}"

        formatted_messages.append({
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "audio_path": audio_url,
            "image_path": image_url,
            "disease_diagnostic": diag,
            "created_at": msg.created_at
        })

    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "messages": formatted_messages
    }

@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: str, db: Session = Depends(get_session)):
    """Supprime une session de chat et tous les messages associés."""
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable")
    db.delete(session)
    db.commit()
    logger.info(f"Session {session_id} supprimée.")
    return None

@router.post("/sessions/{session_id}/chat")
async def send_message(
    session_id: str,
    message: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    audio: Optional[UploadFile] = File(None),
    db: Session = Depends(get_session)
):
    """
    Envoie un message multimodal (texte, audio ou image) à la session et obtient la réponse de l'IA (avec RAG).
    """
    # 1. Vérifier si la session existe
    chat_session = db.get(ChatSession, session_id)
    if not chat_session:
        raise HTTPException(status_code=404, detail="Session introuvable")

    user_text = message or ""
    saved_audio_path = None
    saved_image_path = None
    diagnostic_result = None

    # 2. Gérer l'audio si présent
    if audio:
        ext = os.path.splitext(audio.filename)[1] or ".webm"
        # Générer un nom unique
        filename = f"{uuid.uuid4()}{ext}"
        saved_audio_path = os.path.join(AUDIO_DIR, filename)
        
        # Enregistrer le fichier sur le disque
        audio_content = await audio.read()
        with open(saved_audio_path, "wb") as f:
            f.write(audio_content)
            
        logger.info(f"Audio enregistré : {saved_audio_path}")
        
        # Transcrire la voix en Darija/Français
        mime_type = audio.content_type or "audio/webm"
        transcription = gemini.transcribe_audio(audio_content, mime_type)
        logger.info(f"Transcription audio : {transcription}")
        
        # Fusionner la transcription avec le texte utilisateur
        if user_text:
            user_text = f"{user_text} (Message vocal: {transcription})"
        else:
            user_text = transcription

    # 3. Gérer l'image si présente
    if image:
        ext = os.path.splitext(image.filename)[1] or ".jpg"
        filename = f"{uuid.uuid4()}{ext}"
        saved_image_path = os.path.join(IMAGE_DIR, filename)
        
        image_content = await image.read()
        with open(saved_image_path, "wb") as f:
            f.write(image_content)
            
        logger.info(f"Image enregistrée : {saved_image_path}")
        
        # Lancer le diagnostic visuel de maladie
        mime_type = image.content_type or "image/jpeg"
        diagnostic_result = gemini.diagnose_crop_disease(image_content, mime_type, user_text)
        logger.info(f"Diagnostic généré : {diagnostic_result}")

    # Si aucun contenu n'est fourni, lever une erreur
    if not user_text and not saved_image_path:
        raise HTTPException(
            status_code=400, 
            detail="Le message, l'audio ou l'image doivent être fournis."
        )

    # 4. Enregistrer le message de l'utilisateur en BDD
    user_db_message = Message(
        session_id=session_id,
        role="user",
        content=user_text or "[Image téléversée pour diagnostic]",
        audio_path=saved_audio_path,
        image_path=saved_image_path
    )
    db.add(user_db_message)
    
    # 5. Interroger la base RAG (si on a du texte de recherche)
    rag_query = user_text
    if not rag_query and diagnostic_result and "disease_name" in diagnostic_result:
        # Si c'est juste un diagnostic photo, chercher la fiche associée
        rag_query = f"{diagnostic_result.get('crop', '')} {diagnostic_result.get('disease_name', '')}"
        
    rag_docs = []
    if rag_query:
        rag_docs = rag.search_knowledge_base(rag_query, limit=2)
    context = rag.format_context(rag_docs)

    # 6. Charger l'historique complet pour alimenter le prompt de chat de Gemini
    # Récupérer les 10 derniers messages pour garder de la mémoire sans saturer le contexte
    stmt = select(Message).where(Message.session_id == session_id).order_by(Message.created_at.asc())
    history_messages = db.exec(stmt).all()
    
    # Formater pour le service Gemini
    formatted_history = []
    for msg in history_messages:
        formatted_history.append({
            "role": msg.role,
            "content": msg.content
        })
        
    # Ajouter le message utilisateur actuel s'il n'est pas encore dans formatted_history
    formatted_history.append({
        "role": "user",
        "content": user_text or f"Analyse cette image. Diagnostic : {json.dumps(diagnostic_result)}"
    })

    # 7. Générer la réponse de l'assistant
    # Si on a un diagnostic d'image, on demande à Gemini de l'expliquer de manière amicale
    if diagnostic_result and "error" not in diagnostic_result:
        diag_prompt = (
            f"Tu as analysé l'image et trouvé : {json.dumps(diagnostic_result)}. "
            "Rédige une réponse synthétique à l'agriculteur (en français ou Darija selon sa demande/langue) "
            "expliquant brièvement de quoi il s'agit et le rassurant. Évite d'être trop technique dans les premières phrases, "
            "et invite-le à consulter la fiche de diagnostic ci-dessous pour les traitements détaillés."
        )
        assistant_reply = gemini.generate_chat_response(
            [{"role": "user", "content": diag_prompt}], 
            context
        )
    else:
        assistant_reply = gemini.generate_chat_response(formatted_history, context)

    # 8. Enregistrer le message de l'assistant en BDD
    assistant_db_message = Message(
        session_id=session_id,
        role="assistant",
        content=assistant_reply,
        disease_diagnostic=json.dumps(diagnostic_result) if diagnostic_result else None
    )
    db.add(assistant_db_message)

    # 9. Renommer la session si c'est son tout premier message
    if chat_session.title == "Nouvelle discussion" and user_text:
        # Prendre les 5 premiers mots
        words = user_text.split()
        title_summary = " ".join(words[:5])
        if len(words) > 5:
            title_summary += "..."
        chat_session.title = title_summary
        db.add(chat_session)

    # Mettre à jour le timestamp de la session
    chat_session.updated_at = datetime.utcnow()
    db.add(chat_session)
    
    db.commit()
    db.refresh(assistant_db_message)

    # 10. Formater la réponse API finale
    audio_url = None
    if saved_audio_path:
        audio_url = f"/static/uploads/audio/{os.path.basename(saved_audio_path)}"
        
    image_url = None
    if saved_image_path:
        image_url = f"/static/uploads/images/{os.path.basename(saved_image_path)}"

    return {
        "user_message": {
            "id": user_db_message.id,
            "role": "user",
            "content": user_db_message.content,
            "audio_path": audio_url,
            "image_path": image_url,
            "created_at": user_db_message.created_at
        },
        "assistant_message": {
            "id": assistant_db_message.id,
            "role": "assistant",
            "content": assistant_db_message.content,
            "disease_diagnostic": diagnostic_result,
            "created_at": assistant_db_message.created_at
        }
    }

@router.post("/seed", response_model=SeedResponse)
def seed_database():
    """Endpoint manuel pour vider et re-remplir le RAG avec les données locales."""
    success = rag.init_rag(force_reload=True)
    if success:
        return {"success": True, "message": "Base de connaissances RAG réinitialisée avec succès."}
    else:
        raise HTTPException(
            status_code=500, 
            detail="Erreur lors de l'initialisation de la base vectorielle. Vérifiez les logs."
        )
