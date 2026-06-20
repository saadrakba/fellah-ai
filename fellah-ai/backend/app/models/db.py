from datetime import datetime
from typing import List, Optional
from sqlmodel import Field, Relationship, SQLModel
import uuid

def generate_uuid() -> str:
    return str(uuid.uuid4())

class ChatSession(SQLModel, table=True):
    id: str = Field(default_factory=generate_uuid, primary_key=True)
    title: str = Field(default="Nouvelle discussion")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    messages: List["Message"] = Relationship(back_populates="session", cascade_delete=True)

class Message(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="chatsession.id", index=True)
    role: str = Field(description="user ou assistant")
    content: str
    audio_path: Optional[str] = Field(default=None, description="Chemin du fichier audio enregistré")
    image_path: Optional[str] = Field(default=None, description="Chemin du fichier image associé")
    disease_diagnostic: Optional[str] = Field(default=None, description="Diagnostic JSON si applicable")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    session: ChatSession = Relationship(back_populates="messages")
