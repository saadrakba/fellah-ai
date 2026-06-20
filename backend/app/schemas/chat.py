from datetime import datetime
from typing import List, Optional, Any, Dict
from pydantic import BaseModel

class SessionCreate(BaseModel):
    title: Optional[str] = "Nouvelle discussion"

class SessionResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    audio_path: Optional[str] = None
    image_path: Optional[str] = None
    disease_diagnostic: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True

class SessionDetailResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse]

    class Config:
        from_attributes = True

class SeedResponse(BaseModel):
    success: bool
    message: str
