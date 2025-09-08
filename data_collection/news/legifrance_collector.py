import sys
import os
import json
import logging
from datetime import datetime
import requests
import settings 
from bs4 import BeautifulSoup   # pour nettoyer le HTML

# --- Configuration du logger ---
logger = logging.getLogger("legifrance_collector")
logger.setLevel(logging.INFO)

# Ajouter un handler si pas déjà présent
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    ch.setFormatter(formatter)
    logger.addHandler(ch)

# --- URLs API ---
TOKEN_URL = "https://oauth.piste.gouv.fr/api/oauth/token"
SEARCH_API_URL = "https://api.piste.gouv.fr/dila/legifrance/lf-engine-app/search"
CONSULT_BASE_URL = "https://api.piste.gouv.fr/dila/legifrance/lf-engine-app/consult/jorf"

# ============================
#  Authentification
# ============================
def get_access_token():
    """Récupère un token OAuth2 depuis PISTE"""
    logger.info("Récupération du token OAuth2...")
    payload = {
        "grant_type": "client_credentials",
        "client_id": settings.PISTE_CLIENT_ID,
        "client_secret": settings.PISTE_CLIENT_SECRET,
        "scope": "openid"
    }
    response = requests.post(TOKEN_URL, data=payload)
    response.raise_for_status()
    token_data = response.json()
    logger.info("Token reçu avec succès")
    return token_data["access_token"]

# ============================
#  API Consult (JORF & Articles)
# ============================
def get_text_content(token, text_id):
    """Récupère le contenu complet d'un JORFTEXT"""
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {"textCid": text_id}
    try:
        response = requests.post(CONSULT_BASE_URL, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Erreur récupération texte {text_id}: {e}")
        return None

def extract_articles_from_content(content):
    """Extrait tous les articles d'un texte, y compris ceux dans les sections"""
    articles = []
    if "articles" in content and content["articles"]:
        articles.extend(content["articles"])
    if "sections" in content and content["sections"]:
        for section in content["sections"]:
            if "articles" in section and section["articles"]:
                articles.extend(section["articles"])
            if "sections" in section and section["sections"]:
                for sub_sec in section["sections"]:
                    if isinstance(sub_sec, dict) and "articles" in sub_sec:
                        articles.extend(sub_sec["articles"])
    return articles

# --- Mots-clés bancaires améliorés et plus spécifiques
BANKING_KEYWORDS = {
    # Mots-clés OBLIGATOIRES (au moins 1 requis)
    "mandatory": [
        "établissement de crédit", "banque", "institution financière",
        "services bancaires", "activité bancaire", "opérations bancaires",
        "code monétaire et financier", "ACPR", "autorité de contrôle prudentiel",
        "AMF", "autorité des marchés financiers", "supervision bancaire"
    ],
    
    # Mots-clés de PRODUITS bancaires (bonus si présents)
    "products": [
        "compte de dépôt", "compte courant", "livret d'épargne", "livret A",
        "plan d'épargne logement", "PEL", "compte épargne logement", "CEL",
        "plan d'épargne en actions", "PEA", "assurance-vie",
        "plan d'épargne retraite", "PER", "PERP", "contrat Madelin"
    ],
    
    # Mots-clés de CRÉDIT (bonus si présents)
    "credit": [
        "prêt immobilier", "crédit immobilier", "crédit à la consommation",
        "prêt personnel", "crédit revolving", "découvert autorisé",
        "taux effectif global", "TEG", "TAEG", "taux d'usure",
        "surendettement", "fichier des incidents", "FICP"
    ],
    
    # Mots-clés de SERVICES financiers (bonus si présents)
    "services": [
        "services de paiement", "virement bancaire", "prélèvement SEPA",
        "carte de crédit", "carte de débit", "moyens de paiement",
        "conseil en investissement", "gestion de portefeuille",
        "réception et transmission d'ordres"
    ],
    
    # Mots-clés d'EXCLUSION (si présents, le texte est moins pertinent)
    "exclusion": [
        "sécurité sociale", "cotisations sociales", "prestations sociales",
        "caisse de retraite", "régime de retraite", "allocation familiale",
        "assurance maladie obligatoire", "CMU", "aide sociale",
        "collectivité territoriale", "fonction publique"
    ]
}

def clean_html(raw_html: str) -> str:
    """Supprime les balises HTML pour faciliter la recherche"""
    return BeautifulSoup(raw_html, "html.parser").get_text(" ") if raw_html else ""

def is_text_relevant(content):
    """Vérifie si un texte est pertinent pour un conseiller bancaire avec scoring amélioré"""
    if not content:
        return False
    
    # Récupération du contenu à analyser
    title = content.get("title", "").lower()
    notice = content.get("notice", "").lower() if content.get("notice") else ""
    
    # Analyse des articles
    all_article_content = ""
    for article in content.get("articles", []):
        if "content" in article:
            all_article_content += " " + clean_html(article["content"]).lower()
    
    # Texte complet à analyser
    full_text = f"{title} {notice} {all_article_content}"
    
    # Scoring
    mandatory_score = 0
    product_score = 0
    credit_score = 0
    service_score = 0
    exclusion_penalty = 0
    
    # Vérification des mots-clés obligatoires
    for keyword in BANKING_KEYWORDS["mandatory"]:
        if keyword.lower() in full_text:
            mandatory_score += 1
            if keyword.lower() in title:  # Bonus si dans le titre
                mandatory_score += 2
    
    # Vérification des produits bancaires
    for keyword in BANKING_KEYWORDS["products"]:
        if keyword.lower() in full_text:
            product_score += 1
            if keyword.lower() in title:
                product_score += 1
    
    # Vérification des crédits
    for keyword in BANKING_KEYWORDS["credit"]:
        if keyword.lower() in full_text:
            credit_score += 1
            if keyword.lower() in title:
                credit_score += 1
    
    # Vérification des services
    for keyword in BANKING_KEYWORDS["services"]:
        if keyword.lower() in full_text:
            service_score += 1
            if keyword.lower() in title:
                service_score += 1
    
    # Pénalités pour les exclusions
    for keyword in BANKING_KEYWORDS["exclusion"]:
        if keyword.lower() in full_text:
            exclusion_penalty += 2
            if keyword.lower() in title:
                exclusion_penalty += 3
    
    # Score final
    total_score = mandatory_score + product_score + credit_score + service_score - exclusion_penalty
    
    # Critères de décision plus stricts
    is_relevant = (
        mandatory_score >= 1 and  # Au moins 1 mot-clé obligatoire
        total_score >= 5 and      # Score minimum de 5
        exclusion_penalty < 4     # Pas trop de mots d'exclusion
    )
    
    # Log pour debug
    if is_relevant:
        logger.info(f"✅ Texte pertinent: {title[:100]}... (Score: {total_score})")
    else:
        logger.info(f"❌ Texte non pertinent: {title[:100]}... (Score: {total_score}, Mandatory: {mandatory_score}, Exclusion: {exclusion_penalty})")
    
    return is_relevant

# ============================
#  API Search améliorée
# ============================
def search_legifrance_banking_focused(token):
    """Recherche ultra-ciblée sur la réglementation bancaire"""
    all_results = []
    page_size = 20  # Augmenté pour plus de résultats
    page_number = 1
    total_results = None

    while True:
        logger.info(f"Récupération page {page_number}...")
        
        # Recherche beaucoup plus spécifique
        payload = {
            "recherche": {
                "filtres": [
                    {"valeurs": ["LOI", "ORDONNANCE", "DECRET", "ARRETE"], "facette": "NATURE"},
                    {"dates": {"start": "2018-01-01", "end": datetime.now().strftime("%Y-%m-%d")}, "facette": "DATE_PUBLICATION"}
                ],
                "sort": "PERTINENCE_DESC",  # Tri par pertinence
                "champs": [
                    {
                        "criteres": [
                            # Termes très spécifiques au secteur bancaire
                            {"valeur": "\"code monétaire et financier\"", "operateur": "OU", "typeRecherche": "EXACTE"},
                            {"valeur": "\"établissement de crédit\"", "operateur": "OU", "typeRecherche": "EXACTE"},
                            {"valeur": "ACPR \"autorité de contrôle prudentiel\"", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"},
                            {"valeur": "\"services bancaires\" \"opérations bancaires\"", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"},
                            {"valeur": "\"crédit immobilier\" \"prêt immobilier\"", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"},
                            {"valeur": "\"livret A\" \"plan épargne logement\"", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"},
                            {"valeur": "\"services de paiement\" SEPA", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"},
                            {"valeur": "\"conseil en investissement\" MiFID", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"},
                            {"valeur": "\"taux d'usure\" \"taux effectif global\"", "operateur": "OU", "typeRecherche": "UN_DES_MOTS"}
                        ],
                        "operateur": "OU",
                        "typeChamp": "ALL"
                    }
                ],
                "pageSize": page_size,
                "pageNumber": page_number,
                "operateur": "ET",
                "typePagination": "DEFAUT"
            },
            "fond": "LODA_DATE"
        }

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        response = requests.post(SEARCH_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

        results_page = data.get("results", [])
        for result in results_page:
            target_id = None
            if result.get("titles"):
                for t in result["titles"]:
                    cid = t.get("cid")
                    if cid and cid.startswith("JORFTEXT"):
                        target_id = cid
                        break
            if not target_id:
                text_id = result.get("id")
                if text_id and text_id.startswith("JORFTEXT"):
                    target_id = text_id

            if target_id:
                logger.info(f"Récupération contenu complet du texte {target_id}...")
                full_content = get_text_content(token, target_id)
                if full_content:
                    result["full_content"] = full_content
                    result["articles"] = extract_articles_from_content(full_content)
                    result["pertinent"] = is_text_relevant(full_content)
                else:
                    result["articles"] = []
                    result["pertinent"] = False
            else:
                result["articles"] = []
                result["pertinent"] = False

        # Ne garder que les résultats pertinents
        relevant_results = [r for r in results_page if r.get("pertinent", False)]
        all_results.extend(relevant_results)

        if total_results is None:
            total_results = data.get("totalResultNumber", 0)
            total_pages = (total_results // page_size) + (1 if total_results % page_size > 0 else 0)
            logger.info(f"Total documents: {total_results}, total pages: {total_pages}")

        # Arrêt si on a assez de résultats pertinents ou fin des pages
        if len(all_results) >= 50 or page_number >= min(total_pages, 10):  # Max 10 pages
            break
        page_number += 1

    logger.info(f"🎯 Résultats pertinents trouvés: {len(all_results)}")
    return all_results

# ============================
#  Sauvegarde avec statistiques
# ============================
def save_results(data):
    """Sauvegarde avec statistiques de pertinence"""
    save_path = settings.RAW_DATA_PATH / "legifrance"
    save_path.mkdir(parents=True, exist_ok=True)
    
    # Statistiques
    total_docs = len(data["results"])
    relevant_docs = len([r for r in data["results"] if r.get("pertinent", False)])
    
    stats = {
        "total_documents": total_docs,
        "documents_pertinents": relevant_docs,
        "taux_pertinence": round((relevant_docs / total_docs * 100), 2) if total_docs > 0 else 0,
        "date_collecte": datetime.now().isoformat()
    }
    
    data["statistiques"] = stats
    
    filename = f"legifrance_banking_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    filepath = save_path / filename
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    logger.info(f"✅ Résultats sauvegardés dans {filepath}")
    logger.info(f"📊 Statistiques: {relevant_docs}/{total_docs} documents pertinents ({stats['taux_pertinence']}%)")

# ============================
#  Orchestration
# ============================
def collect_legifrance():
    try:
        token = get_access_token()
        results = search_legifrance_banking_focused(token)
        save_results({"results": results})
    except Exception as e:
        logger.error(f"Erreur lors de la collecte Légifrance: {e}")
        raise

if __name__ == "__main__":
    collect_legifrance()