import os
import chromadb
from app.config import settings

_client = None

def get_chroma_client():
    global _client
    if _client is None:
        # S'assurer que le dossier data/chroma existe
        os.makedirs(settings.CHROMA_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=settings.CHROMA_DIR)
    return _client

def get_collection(collection_name="fellah_knowledge"):
    client = get_chroma_client()
    # Retourne ou crée la collection de documents
    return client.get_or_create_collection(name=collection_name)
