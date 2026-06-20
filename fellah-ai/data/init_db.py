import os
import sys

# Ajouter le répertoire 'backend' au chemin système pour importer les modules de l'application
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(os.path.join(project_root, "backend"))

# Charger les variables d'environnement depuis le fichier .env du backend
from dotenv import load_dotenv
env_path = os.path.join(project_root, "backend", ".env")
load_dotenv(env_path)

from app.services.rag_service import ingest_document

def init_database():
    docs_dir = os.path.join(current_dir, "documents")
    
    if not os.path.exists(docs_dir):
        print(f"❌ Répertoire de documents non trouvé : {docs_dir}")
        return
        
    files = [f for f in os.listdir(docs_dir) if f.endswith(".md")]
    
    if not files:
        print("⚠️ Aucun fichier markdown trouvé à ingérer.")
        return
        
    print(f"🚀 Initialisation de la base de connaissances vectorielle ChromaDB...")
    print(f"Trouvé {len(files)} fichiers dans {docs_dir}")
    
    for filename in files:
        file_path = os.path.join(docs_dir, filename)
        title = filename.replace(".md", "").replace("_", " ").title()
        
        print(f"📖 Lecture de '{filename}'...")
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text_content = f.read()
                
            print(f"⚡ Indexation et vectorisation de '{title}'...")
            chunks_added = ingest_document(text_content, title=title, category="agriculture_maroc")
            
            if chunks_added:
                print(f"✅ Ingestion réussie : {chunks_added} blocs ajoutés.")
            else:
                print(f"❌ Échec de l'ingestion.")
        except Exception as e:
            print(f"💥 Erreur lors du traitement de '{filename}' : {e}")
            
    print("\n🎉 Fin de l'initialisation de la base vectorielle !")

if __name__ == "__main__":
    init_database()
