import logging
import json
import os
from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from app.config import settings
from app.services.gemini import get_client

logger = logging.getLogger(__name__)

COLLECTION_NAME = "fellah_agro_docs"
EMBEDDING_DIM = 768  # Dimension standard de text-embedding-004 de Google Gemini
KNOWLEDGE_BASE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
    "data", "knowledge_base.json"
)

# Initialisation du client Qdrant local
# Utilise un stockage sur disque local spécifié dans config.py
qdrant_client = None
try:
    qdrant_client = QdrantClient(path=settings.qdrant_url)
    logger.info(f"Qdrant connecté sur le stockage local : {settings.qdrant_url}")
except Exception as e:
    logger.error(f"Erreur d'initialisation de Qdrant: {e}")

def _load_raw_knowledge_base() -> List[Dict[str, Any]]:
    """Charge le fichier JSON contenant la base de connaissances agricole."""
    if not os.path.exists(KNOWLEDGE_BASE_PATH):
        logger.error(f"Fichier de connaissances introuvable à : {KNOWLEDGE_BASE_PATH}")
        return []
    try:
        with open(KNOWLEDGE_BASE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Erreur de lecture du fichier de connaissances: {e}")
        return []

def get_embedding(text: str) -> List[float]:
    """Génère l'embedding d'un texte via Gemini text-embedding-004."""
    gemini_client = get_client()
    if not gemini_client:
        raise ValueError("Client Gemini non configuré pour la vectorisation.")
    
    try:
        response = gemini_client.models.embed_content(
            model='text-embedding-004',
            contents=text
        )
        # Recupère l'embedding du premier élément
        return response.embeddings[0].values
    except Exception as e:
        logger.error(f"Erreur lors de la génération de l'embedding: {e}")
        raise e

def init_rag(force_reload: bool = False) -> bool:
    """
    Initialise la collection Qdrant et indexe les documents de la base de connaissances.
    Si Gemini n'est pas actif, on logge simplement.
    """
    if qdrant_client is None:
        logger.error("Qdrant n'est pas initialisé.")
        return False
        
    docs = _load_raw_knowledge_base()
    if not docs:
        logger.warning("Aucun document à indexer.")
        return False
        
    gemini_client = get_client()
    if not gemini_client:
        logger.warning("Gemini n'est pas configuré. Indexation vectorielle ignorée. RAG fonctionnera en mode simulation textuelle.")
        return True

    try:
        # Check if collection exists
        collections = qdrant_client.get_collections().collections
        exists = any(c.name == COLLECTION_NAME for c in collections)
        
        if exists and not force_reload:
            logger.info(f"La collection Qdrant '{COLLECTION_NAME}' existe déjà. Saut de l'indexation.")
            return True
            
        if exists and force_reload:
            qdrant_client.delete_collection(COLLECTION_NAME)
            logger.info(f"Ancienne collection '{COLLECTION_NAME}' supprimée.")
            
        # Create collection
        qdrant_client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE)
        )
        logger.info(f"Collection Qdrant '{COLLECTION_NAME}' créée.")
        
        points = []
        for idx, doc in enumerate(docs):
            # Combine fields to embed
            text_to_embed = f"Titre : {doc['title']}\nCulture : {doc['crop']}\nCatégorie : {doc['category']}\nContenu : {doc['content']}\nMots-clés : {', '.join(doc['tags'])}"
            
            logger.info(f"Vectorisation du document [{doc['id']}]...")
            vector = get_embedding(text_to_embed)
            
            points.append(
                PointStruct(
                    id=idx,
                    vector=vector,
                    payload=doc
                )
            )
            
        if points:
            qdrant_client.upsert(
                collection_name=COLLECTION_NAME,
                wait=True,
                points=points
            )
            logger.info(f"Indexation réussie de {len(points)} documents dans Qdrant.")
            return True
            
    except Exception as e:
        logger.error(f"Erreur d'initialisation du RAG dans Qdrant: {e}")
        return False
        
    return False

def _keyword_search_fallback(query: str, limit: int = 2) -> List[Dict[str, Any]]:
    """
    Recherche par mots-clés simple et efficace en Python.
    Utilisée si le service d'embedding n'est pas actif.
    """
    logger.info("RAG : Exécution de la recherche de secours par mots-clés.")
    docs = _load_raw_knowledge_base()
    query_words = [w.lower() for w in query.replace("?", "").replace(".", "").split() if len(w) > 2]
    
    if not query_words:
        return docs[:limit]
        
    scored_docs = []
    for doc in docs:
        score = 0
        doc_text = f"{doc['title']} {doc['crop']} {doc['category']} {doc['content']} {' '.join(doc['tags'])}".lower()
        
        for word in query_words:
            # Poids plus élevé pour la correspondance exacte de culture ou de tags
            if word in doc['crop'].lower():
                score += 5
            if word in [t.lower() for t in doc['tags']]:
                score += 3
            if word in doc_text:
                score += 1
                
        if score > 0:
            scored_docs.append((score, doc))
            
    # Trier par score descendant
    scored_docs.sort(key=lambda x: x[0], reverse=True)
    return [doc for score, doc in scored_docs[:limit]]

def search_knowledge_base(query: str, limit: int = 2) -> List[Dict[str, Any]]:
    """
    Recherche les documents agricoles les plus pertinents pour une requête donnée.
    Tente la recherche vectorielle avec Qdrant, et bascule sur le recherche textuelle si nécessaire.
    """
    gemini_client = get_client()
    if not gemini_client or qdrant_client is None:
        return _keyword_search_fallback(query, limit)
        
    try:
        # Check if collection exists first, if not, try to init
        collections = qdrant_client.get_collections().collections
        if not any(c.name == COLLECTION_NAME for c in collections):
            logger.info("Collection Qdrant absente lors de la recherche. Initialisation...")
            if not init_rag():
                return _keyword_search_fallback(query, limit)
                
        # Generate query embedding
        query_vector = get_embedding(query)
        
        # Search Qdrant
        search_result = qdrant_client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_vector,
            limit=limit
        )
        
        results = []
        for hit in search_result:
            results.append(hit.payload)
            
        logger.info(f"RAG Vectoriel : {len(results)} résultats trouvés.")
        return results
        
    except Exception as e:
        logger.error(f"Erreur lors de la recherche vectorielle: {e}. Bascule sur la recherche par mots-clés.")
        return _keyword_search_fallback(query, limit)

def format_context(docs: List[Dict[str, Any]]) -> str:
    """Formate les fiches récupérées pour les injecter sous forme de texte dans le prompt."""
    if not docs:
        return "Aucune documentation locale disponible pour cette requête."
        
    formatted_chunks = []
    for doc in docs:
        formatted_chunks.append(
            f"--- FICHE TECHNIQUE : {doc['title']} ({doc['crop']}) ---\n"
            f"Catégorie : {doc['category']}\n"
            f"Détails : {doc['content']}\n"
        )
    return "\n".join(formatted_chunks)
