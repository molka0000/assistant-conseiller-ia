import sys
import os
import json
import requests
from datetime import datetime
from pathlib import Path
import logging
import re
import settings  # Utilise maintenant le settings.py corrigé

# --- Configuration du logger ---
logger = logging.getLogger("newsapi_collector")
logger.setLevel(logging.INFO)

# Ajouter un handler si pas déjà présent
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    ch.setFormatter(formatter)
    logger.addHandler(ch)

def calculate_banking_relevance_score(article):
    """
    Calcule un score de pertinence bancaire pour un article (0-100)
    
    Args:
        article (dict): Article NewsAPI
    
    Returns:
        int: Score de pertinence (0-100)
    """
    content = f"{article.get('title', '')} {article.get('description', '')}".lower()
    score = 0
    
    # --- Mots-clés ESSENTIELS pour conseiller bancaire (poids élevé) ---
    banking_core_keywords = {
        # Produits bancaires
        'crédit': 15, 'crédit immobilier': 20, 'crédit consommation': 18,
        'prêt': 15, 'emprunt': 12, 'hypothèque': 15,
        'épargne': 18, 'livret': 15, 'assurance vie': 20,
        'placement': 18, 'investissement': 15,
        
        # Taux et conditions
        'taux': 20, 'taux d\'intérêt': 25, 'taux directeur': 22,
        'euribor': 20, 'spread': 15, 'marge': 12,
        
        # Réglementation bancaire
        'bâle': 25, 'mifid': 20, 'dsp2': 18, 'rgpd': 10,
        'compliance': 15, 'risque': 18, 'capital': 15,
        'liquidité': 18, 'solvabilité': 20,
        
        # Institutions
        'bce': 20, 'banque centrale européenne': 25,
        'acpr': 25, 'amf': 20, 'banque de france': 22,
        'eba': 18, 'esma': 15,
        
        # Services bancaires
        'compte courant': 15, 'découvert': 15,
        'carte bancaire': 12, 'virement': 10,
        'fintech': 15, 'néobanque': 18,
        'paiement': 12, 'mobile banking': 15
    }
    
    # --- Mots-clés SPÉCIALISÉS (poids moyen) ---
    specialized_keywords = {
        'stress test': 15, 'audit': 12, 'contrôle interne': 15,
        'lutte anti-blanchiment': 18, 'kyc': 15,
        'open banking': 15, 'blockchain': 10,
        'crypto': 8, 'financement': 12,
        'trésorerie': 15, 'cash management': 12,
        'private banking': 18, 'wealth management': 15
    }
    
    # --- Mots-clés CONTEXTUELS (poids faible) ---
    contextual_keywords = {
        'banque': 8, 'bancaire': 10, 'financier': 8,
        'économie': 5, 'marché': 8, 'client': 5,
        'digital': 6, 'innovation': 5, 'technologie': 4
    }
    
    # Calcul du score par catégorie
    for keyword, weight in banking_core_keywords.items():
        if keyword in content:
            score += weight
            logger.debug(f"Mot-clé core trouvé: '{keyword}' (+{weight})")
    
    for keyword, weight in specialized_keywords.items():
        if keyword in content:
            score += weight
            logger.debug(f"Mot-clé spécialisé trouvé: '{keyword}' (+{weight})")
    
    for keyword, weight in contextual_keywords.items():
        if keyword in content:
            score += weight
            logger.debug(f"Mot-clé contextuel trouvé: '{keyword}' (+{weight})")
    
    # --- Bonus pour sources fiables ---
    reliable_sources = [
        'lesechos.fr', 'latribune.fr', 'challenges.fr',
        'capital.fr', 'bfmbusiness', 'banque-france.fr'
    ]
    
    source_url = article.get('url', '').lower()
    for source in reliable_sources:
        if source in source_url:
            score += 10
            logger.debug(f"Source fiable détectée: {source} (+10)")
            break
    
    # --- Pénalités pour contenu non pertinent ---
    irrelevant_keywords = [
        'sport', 'football', 'célébrité', 'people', 'cinéma',
        'télévision', 'musique', 'mode', 'cuisine', 'voyage',
        'météo', 'horoscope', 'jeux vidéo'
    ]
    
    for keyword in irrelevant_keywords:
        if keyword in content:
            score -= 15
            logger.debug(f"Contenu non pertinent: '{keyword}' (-15)")
    
    # --- Bonus pour mentions d'organismes de régulation ---
    if any(org in content for org in ['acpr', 'amf', 'banque de france', 'bce']):
        score += 15
        logger.debug("Organisme de régulation mentionné (+15)")
    
    # Score final entre 0 et 100
    final_score = max(0, min(100, score))
    
    return final_score

def is_banking_relevant(article, min_score=30):
    """
    Détermine si un article est pertinent pour un conseiller bancaire
    
    Args:
        article (dict): Article NewsAPI
        min_score (int): Score minimum requis (défaut: 30)
    
    Returns:
        tuple: (bool, int) - (pertinent, score)
    """
    score = calculate_banking_relevance_score(article)
    
    # Exclusion explicite de certains sujets
    content = f"{article.get('title', '')} {article.get('description', '')}".lower()
    
    exclude_topics = [
        'politique internationale', 'guerre', 'conflit',
        'accident', 'fait divers', 'scandale people',
        'sport professionnel', 'compétition sportive'
    ]
    
    for topic in exclude_topics:
        if topic in content:
            logger.debug(f"Sujet exclu détecté: {topic}")
            return False, 0
    
    is_relevant = score >= min_score
    
    if is_relevant:
        logger.info(f"Article pertinent (score: {score}): {article.get('title', '')[:50]}...")
    else:
        logger.debug(f"Article non pertinent (score: {score}): {article.get('title', '')[:50]}...")
    
    return is_relevant, score

def collect_news():
    """Collecte les actualités via NewsAPI avec filtrage bancaire robuste"""
    logger.info("Démarrage de la collecte NewsAPI avec filtrage bancaire avancé")
    
    if not settings.NEWS_API_KEY:
        logger.error("Clé API NewsAPI manquante dans le fichier .env!")
        return []
    
    all_articles = []
    
    for query in settings.NEWS_API_QUERIES:
        try:
            params = {
                "q": query,
                "domains": ",".join(settings.NEWSAPI_DOMAINS),
                "language": settings.LANGUAGES[0],
                "pageSize": settings.MAX_RESULTS,
                "apiKey": settings.NEWS_API_KEY,
                "sortBy": "relevancy"
            }
            
            response = requests.get(settings.NEWS_API_URL, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            filtered_articles = []
            total_articles = len(data.get("articles", []))
            
            for article in data.get("articles", []):
                is_relevant, score = is_banking_relevant(article)
                
                if is_relevant:
                    # Ajouter le score à l'article
                    article["banking_relevance_score"] = score
                    article["collected_at"] = datetime.utcnow().isoformat()
                    article["source_type"] = "newsapi"
                    article["query_used"] = query
                    filtered_articles.append(article)
            
            logger.info(f"Query '{query}': {len(filtered_articles)}/{total_articles} articles pertinents retenus")
            all_articles.extend(filtered_articles)
            
        except Exception as e:
            logger.error(f"Erreur pour '{query}': {str(e)}")
    
    # Supprimer les doublons et trier par score
    unique_articles = remove_duplicates(all_articles)
    
    # Trier par score de pertinence décroissant
    unique_articles.sort(key=lambda x: x.get('banking_relevance_score', 0), reverse=True)
    
    # Sauvegarde des résultats
    if unique_articles:
        save_path = Path(settings.RAW_DATA_PATH) / "newsapi"
        save_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"newsapi_banking_{timestamp}.json"
        file_path = save_path / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(unique_articles, f, indent=2, ensure_ascii=False)
        
        # Statistiques de filtrage
        avg_score = sum(art.get('banking_relevance_score', 0) for art in unique_articles) / len(unique_articles)
        high_relevance = len([art for art in unique_articles if art.get('banking_relevance_score', 0) >= 50])
        
        logger.info(f"✅ {len(unique_articles)} articles bancaires sauvegardés dans {file_path}")
        logger.info(f"📊 Score moyen: {avg_score:.1f}, Articles haute pertinence (≥50): {high_relevance}")
    
    return unique_articles

def remove_duplicates(articles):
    """Élimine les articles en double basés sur l'URL"""
    seen = set()
    unique = []
    for article in articles:
        url = article.get('url')
        if url and url not in seen:
            seen.add(url)
            unique.append(article)
    return unique

if __name__ == "__main__":
    collect_news()