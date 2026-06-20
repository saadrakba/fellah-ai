import logging
import uuid
from app.database import get_collection
from app.services.llm_service import get_embedding, get_query_embedding

logger = logging.getLogger("fellah_ai.rag_service")

def chunk_text(text: str, chunk_size: int = 600, chunk_overlap: int = 120) -> list[str]:
    """
    Découpe un texte en morceaux (chunks) basés sur les mots pour éviter de couper au milieu d'une phrase.
    """
    words = text.split()
    chunks = []
    
    if len(words) <= chunk_size:
        return [text]
        
    step = chunk_size - chunk_overlap
    if step <= 0:
        step = chunk_size
        
    for i in range(0, len(words), step):
        chunk_words = words[i:i + chunk_size]
        chunk = " ".join(chunk_words)
        if chunk.strip():
            chunks.append(chunk)
            
    return chunks

def ingest_document(text: str, title: str, category: str = "general") -> int:
    """
    Découpe et ingère un document dans ChromaDB.
    """
    try:
        collection = get_collection()
        chunks = chunk_text(text)
        
        ids = []
        embeddings = []
        metadatas = []
        documents = []
        
        for idx, chunk in enumerate(chunks):
            doc_id = f"{uuid.uuid4()}"
            # Obtenir l'embedding via l'API Gemini
            vector = get_embedding(chunk)
            
            ids.append(doc_id)
            embeddings.append(vector)
            metadatas.append({
                "title": title,
                "category": category,
                "chunk_index": idx
            })
            documents.append(chunk)
            
        # Ingestion par lots
        if ids:
            collection.add(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=documents
            )
            logger.info(f"Ingéré {len(ids)} chunks pour le document '{title}'")
            return len(ids)
            
    except Exception as e:
        logger.error(f"Erreur lors de l'ingestion du document '{title}' : {e}")
        return 0

def query_knowledge_base(query: str, n_results: int = 3) -> str:
    """
    Recherche dans la base vectorielle ChromaDB et renvoie un contexte consolidé.
    """
    try:
        collection = get_collection()
        
        # Si la collection est vide, retourner vide
        if collection.count() == 0:
            logger.warning("La base de connaissances ChromaDB est vide.")
            return ""
            
        # Obtenir l'embedding de la requête
        query_vector = get_query_embedding(query)
        
        # Requête dans Chroma
        results = collection.query(
            query_embeddings=[query_vector],
            n_results=n_results
        )
        
        if not results or not results['documents'] or not results['documents'][0]:
            return ""
            
        context_parts = []
        for i in range(len(results['documents'][0])):
            doc = results['documents'][0][i]
            metadata = results['metadatas'][0][i] if results['metadatas'] else {}
            title = metadata.get("title", "Guide Agricole")
            context_parts.append(f"[Source: {title}]\n{doc}")
            
        return "\n\n---\n\n".join(context_parts)
        
    except Exception as e:
        logger.error(f"Erreur lors de la recherche RAG : {e}")
        return ""
