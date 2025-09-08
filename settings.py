import os
from pathlib import Path
from dotenv import load_dotenv

# Chemin de base du projet
BASE_DIR = Path(__file__).resolve().parent.parent

# Charger les variables d'environnement
#load_dotenv(BASE_DIR /".env")
load_dotenv()

# --- MongoDB ---
MONGO_URI = os.getenv("MONGO_URI")

# --- NewsAPI ---
NEWS_API_KEY = os.getenv("NEWS_API_KEY")
NEWS_API_URL = "https://newsapi.org/v2/everything"

# --- PISTE ---
PISTE_CLIENT_ID = os.getenv("PISTE_CLIENT_ID")
PISTE_CLIENT_SECRET = os.getenv("PISTE_CLIENT_SECRET")
PISTE_ENV = os.getenv("PISTE_ENV")

# --- WebStat ---
WEBSTAT_API_KEY = os.getenv("WEBSTAT_API_KEY")
# WEBSTAT_BASE_URL = "https://webstat.banque-france.fr/api/explore/v2.1/observations"

# --- Flux RSS ---
RSS_FEEDS = [
    "https://www.amf-france.org/fr/flux-rss/display/31",
    "https://www.amf-france.org/fr/flux-rss/display/28",
    "https://www.amf-france.org/fr/flux-rss/display/25",
    "https://www.amf-france.org/fr/flux-rss/display/24",
    "https://services.lesechos.fr/rss/les-echos-economie.xml",
    "https://services.lesechos.fr/rss/les-echos-finance-marches.xml",
    "https://www.economie.gouv.fr/cedef/rss",
    "https://www.economie.gouv.fr/cgefi/rss",
    "https://www.economie.gouv.fr/dgccrf/rss",
    "https://www.economie.gouv.fr/daj/rss",
    "https://www.economie.gouv.fr/tracfin/rss"
]

GOV_SITES = [
    {
        "name": "ANC - Recueil secteur bancaire",
        "url": "https://www.anc.gouv.fr/normes-comptables-francaises/recueils-des-normes-comptables",
        "base_url": "https://www.anc.gouv.fr"
    },
    {
        "name": "ANC- rapport-annuel",
        "url": "https://www.anc.gouv.fr/autorite-des-normes-comptables/strategie-rapports-annuel",
        "base_url": "https://www.anc.gouv.fr"
    },
    # Ajoute ici les autres sites
]

NEWSAPI_DOMAINS = [
    # Médias financiers français
    "lesechos.fr",
    "latribune.fr", 
    "challenges.fr",
    "capital.fr",
    "bfmbusiness.bfmtv.com",
    "Journal du geek",
    "Presse-citron"
    
    # Médias généralistes avec sections économiques
    "lemonde.fr",
    "lefigaro.fr",
    "francetvinfo.fr",
    
    # Médias spécialisés
    "banquepopulaire.fr",
    "creditagricole.com"
]

# --- Requêtes optimisées pour conseillers bancaires ---
NEWS_API_QUERIES = [
    # Produits bancaires core
    "crédit immobilier OR emprunt immobilier OR prêt immobilier",
    "crédit consommation OR prêt personnel OR crédit auto",
    "épargne OR livret OR assurance vie OR placement",
    
    # Taux et conditions
    "taux intérêt OR taux directeur OR euribor OR taux crédit",
    "taux épargne OR rendement placement OR performance",
    
    # Réglementation bancaire
    "ACPR OR AMF OR Banque de France OR régulation bancaire",
    "Bâle OR MiFID OR DSP2 OR compliance bancaire",
    "risque crédit OR stress test OR capital bancaire",
    
    # Innovation et services
    "fintech OR néobanque OR banque digitale",
    "open banking OR paiement instantané OR virement",
    "blockchain bancaire OR crypto banque",
    
    # Économie et marchés
    "BCE OR Banque Centrale Européenne OR politique monétaire",
    "marché financier OR bourse OR obligation",
    "inflation OR croissance économique France"
]

# --- Configuration générale ---
LANGUAGES = ["fr"]
MAX_RESULTS = 70  # Par requête
EXCLUDE_KEYWORDS = [
    # Sujets non bancaires
    "sport", "football", "tennis", "rugby",
    "people", "célébrité", "stars", "télé-réalité",
    "mode", "beauté", "cuisine", "voyage",
    "météo", "horoscope", "jeux vidéo", "gaming","Trump"
    
    # Actualités non pertinentes
    "accident", "fait divers", "crime", "justice pénale",
    "politique internationale", "guerre", "conflit armé",
    "santé publique", "pandémie", "vaccin"
]

# --- Configuration de filtrage avancé ---
BANKING_RELEVANCE_CONFIG = {
    "min_score": 30,           # Score minimum pour retenir un article
    "high_relevance_threshold": 50,  # Seuil pour articles haute pertinence
    "max_articles_per_query": 50,    # Limite par requête
    "sort_by_score": True      # Trier par pertinence
}

# --- Sources prioritaires (bonus de score) ---
PRIORITY_SOURCES = [
    "banque-france.fr",
    "acpr.banque-france.fr", 
    "amf-france.org",
    "lesechos.fr",
    "latribune.fr"
    "Journal du geek",
    "Presse-citron"
]

# --- Mots-clés d'alerte (score élevé) ---
ALERT_KEYWORDS = [
    "taux directeur", "inflation", "récession",
    "crise bancaire", "stress test", "faillite banque",
    "nouvelle réglementation", "Bâle IV", "MiFID III"
]


# Chemins de stockage

BASE_DIR = Path(__file__).resolve().parent
RAW_DATA_PATH = BASE_DIR /"docs"/"raw"
PROCESSED_DATA_PATH = BASE_DIR /"docs"/"processed"
