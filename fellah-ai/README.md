# Fellah-AI 🇲🇦

Fellah-AI (الفلاح الذكي) est un conseiller agricole intelligent production-ready pour l'agriculture marocaine. Il intègre un assistant RAG basé sur ChromaDB, une analyse de maladies des plantes en vision (Gemini 1.5 Flash) et un tableau de bord agrométéorologique.

## Structure du Projet
- **`backend/`** : Serveur FastAPI, logique RAG et intégration Gemini.
- **`frontend/`** : Tableau de bord SPA glassmorphic moderne (HTML5 sémantique, CSS3 moderne et JS natif).
- **`data/`** : Base de connaissances locale (fiches Markdown) et script d'ingestion.

## Installation et Lancement

### 1. Configuration des clés API
Éditez le fichier `backend/.env` et ajoutez vos clés API :
```env
GEMINI_API_KEY=votre_cle_gemini_ici
WEATHER_API_KEY=votre_cle_openweathermap_ici (facultatif)
```

### 2. Démarrage rapide (Automatique)
Un environnement virtuel a été automatiquement configuré par Antigravity.
Pour activer et lancer :

```powershell
# Activer l'environnement virtuel
.venv\Scripts\activate

# Indexer les fiches de connaissances (RAG) dans ChromaDB
python data/init_db.py

# Lancer le serveur FastAPI
cd backend
uvicorn app.main:app --reload
```

L'application sera accessible à l'adresse : [http://localhost:8000](http://localhost:8000)

## Fonctionnalités Principales
1. **RAG Agricole Marocain** : Réponses fiables sur l'olivier, l'irrigation goutte-à-goutte, les aides Génération Green, basées sur des documents locaux.
2. **Diagnostic de Maladies (Multimodal)** : Cliquez sur l'icône de l'appareil photo, chargez une photo de feuille malade et obtenez un diagnostic et traitement.
3. **Agrométéo & Conseils** : Météo simulée ou réelle pour Agadir, Meknès, Kenitra, Marrakech, Berkane, Béni Mellal avec des alertes agricoles dynamiques (vent fort, gelée, etc.).
4. **Reconnaissance et Synthèse Vocale** : Dictée vocale pour les requêtes et lecture audio des réponses par synthèse vocale.
