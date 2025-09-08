import sys
import os
import json
import re
import requests
from datetime import datetime
from pathlib import Path
import feedparser
import logging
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
# --- Fonction clean_html intégrée ---
def clean_html(text):
    """
    Nettoie le texte HTML en supprimant les balises et en normalisant le contenu
    
    Args:
        text (str): Texte HTML à nettoyer
    
    Returns:
        str: Texte nettoyé sans HTML
    """
    if not text or not isinstance(text, str):
        return ""
    
    # Supprimer les balises HTML
    text = re.sub(r'<[^>]+>', '', text)
    
    # Décoder les entités HTML courantes
    html_entities = {
        '&amp;': '&',
        '&lt;': '<',
        '&gt;': '>',
        '&quot;': '"',
        '&#39;': "'",
        '&nbsp;': ' ',
        '&hellip;': '...',
        '&mdash;': '—',
        '&ndash;': '–'
    }
    
    for entity, char in html_entities.items():
        text = text.replace(entity, char)
    
    # Nettoyer les espaces multiples
    text = re.sub(r'\s+', ' ', text)
    
    # Supprimer les espaces en début/fin
    text = text.strip()
    
    return text



# --- Votre code de collecte RSS ---
def collect_rss():
    """Collecte les actualités à partir des flux RSS"""
    logger.info("Démarrage de la collecte RSS")
    articles = []
    
    # Vérifiez que des flux RSS sont configurés
    if not settings.RSS_FEEDS:
        logger.error("Aucun flux RSS configuré dans settings.RSS_FEEDS!")
        return []
    
    for feed_url in settings.RSS_FEEDS:
        try:
            logger.info(f"Traitement du flux: {feed_url}")
            feed = feedparser.parse(feed_url)
            
            logger.info(f"Flux '{feed.feed.get('title', 'Sans titre')}' contient {len(feed.entries)} articles")
            
            for entry in feed.entries:
                article = {
                    "title": entry.title,
                    "link": entry.link,
                    "published": entry.get("published", ""),
                    "source": feed_url,
                    "description": clean_html(entry.get("summary", "")),
                    "source_type": "rss",
                    "collected_at": datetime.utcnow().isoformat()
                }
                articles.append(article)
                
        except Exception as e:
            logger.error(f"Erreur avec le flux {feed_url}: {str(e)}")
    
    # Sauvegarde des résultats
    if articles:
        save_path = settings.RAW_DATA_PATH / "rss"
        save_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"rss_{timestamp}.json"
        file_path = save_path / filename
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(articles, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ {len(articles)} articles RSS sauvegardés dans {file_path}")
    else:
        logger.warning("Aucun article collecté!")
    
    return articles

if __name__ == "__main__":
    collect_rss()