import os
import json
import requests
import feedparser
from pathlib import Path
from datetime import datetime
import settings
import re
from urllib.parse import urlparse
import hashlib
from bs4 import BeautifulSoup

def clean_html_content(html_content: str) -> str:
    """
    Nettoie le contenu HTML/RSS et extrait le texte propre.
    """
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, "html.parser")
    # Supprimer les balises indésirables
    for tag in soup.find_all(["mark", "script", "style", "img", "nav", "header", "footer"]):
        tag.decompose()
    
    # Extraire le texte en préservant la structure
    text = soup.get_text(separator=" ", strip=True)
    # Nettoyer les espaces multiples et caractères de contrôle
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)
    return text.strip()

def parse_rss_date(date_string: str) -> str:
    """
    Parse différents formats de date RSS et retourne un format ISO.
    """
    if not date_string:
        return datetime.utcnow().isoformat()
    
    # Utiliser feedparser pour parser la date
    try:
        parsed_time = feedparser._parse_date(date_string)
        if parsed_time:
            return datetime(*parsed_time[:6]).isoformat() + "+00:00"
    except:
        pass
    
    return datetime.utcnow().isoformat()

def get_source_name(url: str, feed_title: str = "") -> str:
    """
    Détermine le nom de la source basé sur l'URL.
    """
    url_lower = url.lower()
    
    if 'amf-france.org' in url_lower:
        return "AMF - Autorité des Marchés Financiers"
    elif 'lesechos.fr' in url_lower:
        return "Les Echos"
    elif 'economie.gouv.fr' in url_lower:
        if 'cedef' in url_lower:
            return "CEDEF - Ministère de l'Économie"
        elif 'cgefi' in url_lower:
            return "CGEFI - Ministère de l'Économie"
        elif 'dgccrf' in url_lower:
            return "DGCCRF - Ministère de l'Économie"
        elif 'daj' in url_lower:
            return "DAJ - Ministère de l'Économie"
        elif 'tracfin' in url_lower:
            return "TRACFIN - Ministère de l'Économie"
        else:
            return "Ministère de l'Économie"
    elif feed_title:
        return clean_html_content(feed_title)
    else:
        try:
            parsed = urlparse(url)
            return parsed.netloc.replace('www.', '').title()
        except:
            return 'RSS Feed'

def generate_banking_tags(title: str, content: str, description: str, url: str, categories: list) -> list:
    """
    Génère les tags pour un conseiller bancaire.
    """
    tags = []
    
    # Construire le texte complet pour l'analyse
    full_text = f"{title} {content} {description} {' '.join(categories)}".lower()
    
    # Tags bancaires pour conseillers
    banking_tags = {
        "credit": ["crédit", "prêt", "emprunt", "financement", "taux d'intérêt", "rachat de crédit"],
        "epargne": ["épargne", "livret", "pel", "cel", "assurance vie", "plan épargne"],
        "placements": ["placement", "investissement", "portefeuille", "rendement", "diversification"],
        "fiscalite": ["impôt", "fiscalité", "plus-value", "défiscalisation", "pea"],
        "reglementation": ["réglementation", "amf", "acpr", "mifid", "directive", "loi"],
        "marches-financiers": ["bourse", "marché", "action", "obligation", "cac 40"],
        "banque": ["banque", "bancaire", "établissement de crédit", "secteur bancaire"],
        "immobilier": ["immobilier", "scpi", "investissement locatif", "déficit foncier"],
        "assurance": ["assurance", "assurance vie", "contrat", "bénéficiaire"],
        "fintech": ["fintech", "digital", "innovation", "technologie", "blockchain"]
    }
    
    # Tags spécifiques AMF
    amf_tags = {
        "amf-sanctions": ["sanction", "amende", "blâme", "interdiction"],
        "amf-agrement": ["agrément", "autorisation", "habilitation"],
        "amf-communication": ["communication financière", "prospectus", "document"],
        "etablissement-credit": ["établissement de crédit", "prestataire de services"]
    }
    
    # Recherche des tags
    for tag, keywords in banking_tags.items():
        for keyword in keywords:
            if keyword in full_text:
                tags.append(tag)
                break
    
    for tag, keywords in amf_tags.items():
        for keyword in keywords:
            if keyword in full_text:
                tags.append(tag)
                break
    
    # Tags basés sur la source
    if 'amf-france.org' in url.lower():
        tags.append('source-amf')
    elif 'lesechos.fr' in url.lower():
        tags.append('les-echos')
    elif 'economie.gouv.fr' in url.lower():
        tags.append('source-gouvernement')
    
    return list(set(tags))  # Suppression des doublons

def categorize_item(title: str, content: str, description: str, url: str) -> str:
    """
    Catégorise un article pour un conseiller bancaire.
    """
    full_text = f"{title} {content} {description}".lower()
    url_lower = url.lower()
    
    # Catégories spécifiques par source
    if 'amf-france.org' in url_lower:
        if any(word in full_text for word in ['sanction', 'amende', 'blâme']):
            return "AMF - Sanctions"
        elif any(word in full_text for word in ['agrément', 'autorisation']):
            return "AMF - Agréments"
        elif any(word in full_text for word in ['communication', 'prospectus']):
            return "AMF - Communications"
        else:
            return "Réglementation Financière"
    
    # Catégories générales
    if any(word in full_text for word in ['crédit', 'prêt', 'emprunt', 'financement']):
        return "Crédit & Financement"
    elif any(word in full_text for word in ['épargne', 'livret', 'placement', 'investissement']):
        return "Épargne & Placements"
    elif any(word in full_text for word in ['impôt', 'fiscalité', 'défiscalisation']):
        return "Fiscalité"
    elif any(word in full_text for word in ['bourse', 'marché', 'action', 'obligation']):
        return "Marchés Financiers"
    elif any(word in full_text for word in ['banque', 'bancaire', 'secteur bancaire']):
        return "Secteur Bancaire"
    elif any(word in full_text for word in ['immobilier', 'scpi', 'investissement locatif']):
        return "Immobilier"
    else:
        return "Actualités Financières"

def calculate_relevance(title: str, content: str, description: str, url: str) -> int:
    """
    Calcule un score de pertinence pour un conseiller bancaire (0-100).
    """
    score = 0
    full_text = f"{title} {content} {description}".lower()
    
    # Mots-clés haute priorité
    high_priority = ['taux', 'crédit', 'épargne', 'placement', 'réglementation', 'amf']
    for keyword in high_priority:
        if keyword in title.lower():
            score += 20
        elif keyword in full_text:
            score += 10
    
    # Bonus pour sources officielles
    if 'amf-france.org' in url.lower():
        score += 25
    elif 'economie.gouv.fr' in url.lower():
        score += 20
    elif 'lesechos.fr' in url.lower():
        score += 15
    
    return min(100, score)

def fetch_and_parse_rss(url: str) -> list:
    """
    Récupère et parse un flux RSS.
    """
    try:
        print(f"Récupération du flux: {url}")
        
        # Configuration des headers
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Récupération du flux
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Parse avec feedparser
        feed = feedparser.parse(response.content)
        
        if feed.bozo and feed.bozo_exception:
            print(f"Warning: Flux mal formé - {feed.bozo_exception}")
        
        documents = []
        
        for entry in feed.entries:
            try:
                # Extraction des données de base
                title = clean_html_content(getattr(entry, 'title', ''))
                
                # Contenu (essayer plusieurs champs)
                content = ""
                if hasattr(entry, 'content') and entry.content:
                    content = clean_html_content(entry.content[0].value if isinstance(entry.content, list) else entry.content)
                elif hasattr(entry, 'summary'):
                    content = clean_html_content(entry.summary)
                elif hasattr(entry, 'description'):
                    content = clean_html_content(entry.description)
                
                description = clean_html_content(getattr(entry, 'summary', content))
                
                # URL
                link = getattr(entry, 'link', url)
                
                # Date
                date_str = ""
                if hasattr(entry, 'published'):
                    date_str = parse_rss_date(entry.published)
                elif hasattr(entry, 'updated'):
                    date_str = parse_rss_date(entry.updated)
                else:
                    date_str = datetime.utcnow().isoformat()
                
                # Auteur
                author = clean_html_content(getattr(entry, 'author', ''))
                
                # Catégories
                categories = []
                if hasattr(entry, 'tags'):
                    categories = [clean_html_content(tag.term) for tag in entry.tags if hasattr(tag, 'term')]
                
                # Génération de l'ID unique
                unique_base = getattr(entry, 'id', link if link != url else title + date_str)
                item_hash = hashlib.md5(unique_base.encode()).hexdigest()[:16]
                item_id = f"rss_{item_hash}"
                
                # Source
                source_name = get_source_name(link, getattr(feed.feed, 'title', ''))
                
                # Tags et catégorie
                tags = generate_banking_tags(title, content, description, link, categories)
                category = categorize_item(title, content, description, link)
                
                # Score de pertinence
                relevance_score = calculate_relevance(title, content, description, link)
                
                # Construction de la description complète
                full_description = f"Titre: {title}"
                if author:
                    full_description += f"\nAuteur: {author}"
                if categories:
                    full_description += f"\nCatégories: {', '.join(categories)}"
                if description:
                    full_description += f"\n{description}"
                
                # Limitation du contenu
                if len(content) > 500:
                    content = content[:497] + "..."
                
                # Structure finale
                document = {
                    "id": item_id,
                    "source": source_name,
                    "title": title,
                    "date": date_str,
                    "url": link,
                    "type": "rss",
                    "content": content,
                    "description": full_description,
                    "category": category,
                    "tags": tags,
                    "nature": "ARTICLE",
                    "nor": "",
                    "etat": "VIGUEUR",
                    "pertinent": relevance_score >= 30,
                    "nb_articles": 1,
                    "collected_at": datetime.utcnow().isoformat()
                }
                
                documents.append(document)
                
            except Exception as e:
                print(f"Erreur traitement entrée: {e}")
                continue
        
        print(f"✓ {len(documents)} articles récupérés de {url}")
        return documents
        
    except Exception as e:
        print(f"✗ Erreur récupération {url}: {e}")
        return []

def process_all_rss_feeds():
    """
    Traite tous les flux RSS définis dans settings.py
    """
    print("=== Traitement des flux RSS pour Conseiller Bancaire ===")
    
    all_documents = []
    
    # Récupération des flux RSS depuis settings
    rss_feeds = getattr(settings, 'RSS_FEEDS', [])
    
    if not rss_feeds:
        print("Aucun flux RSS trouvé dans settings.RSS_FEEDS")
        return
    
    print(f"Flux RSS à traiter: {len(rss_feeds)}")
    
    for feed_url in rss_feeds:
        documents = fetch_and_parse_rss(feed_url)
        all_documents.extend(documents)
    
    # Suppression des doublons par ID
    seen = set()
    unique_documents = []
    for doc in all_documents:
        if doc["id"] not in seen:
            seen.add(doc["id"])
            unique_documents.append(doc)
    
    # Tri par date (plus récent en premier)
    unique_documents.sort(key=lambda x: x.get("date", ""), reverse=True)
    
    # Calcul des statistiques
    pertinent_count = sum(1 for doc in unique_documents if doc.get("pertinent", False))
    categories = {}
    sources = {}
    tags_count = {}
    
    for doc in unique_documents:
        # Comptage par catégorie
        cat = doc.get("category", "Non classé")
        categories[cat] = categories.get(cat, 0) + 1
        
        # Comptage par source
        source = doc.get("source", "Inconnue")
        sources[source] = sources.get(source, 0) + 1
        
        # Comptage des tags
        for tag in doc.get("tags", []):
            tags_count[tag] = tags_count.get(tag, 0) + 1
    
    # Structure finale
    result = {
        "documents": unique_documents,
        "metadata": {
            "total_documents": len(unique_documents),
            "documents_pertinents": pertinent_count,
            "taux_pertinence": round((pertinent_count / len(unique_documents) * 100), 2) if unique_documents else 0,
            "categories": categories,
            "sources": sources,
            "tags_populaires": dict(sorted(tags_count.items(), key=lambda x: x[1], reverse=True)[:15]),
            "processing_date": datetime.utcnow().isoformat(),
            "rss_feeds_processed": len(rss_feeds)
        }
    }
    
    # Sauvegarde
    output_dir = settings.PROCESSED_DATA_PATH 
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = output_dir / f"rss_merged_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n=== RÉSULTATS ===")
    print(f"✓ Documents traités: {len(unique_documents)}")
    print(f"✓ Documents pertinents: {pertinent_count}")
    print(f"✓ Taux de pertinence: {result['metadata']['taux_pertinence']}%")
    print(f"✓ Fichier sauvegardé: {output_file}")
    
    if sources:
        print(f"\n📰 SOURCES:")
        for source, count in sorted(sources.items(), key=lambda x: x[1], reverse=True):
            print(f"   • {source}: {count} articles")
    
    if categories:
        print(f"\n📋 CATÉGORIES:")
        for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            print(f"   • {cat}: {count} articles")
    
    return result

if __name__ == "__main__":
    process_all_rss_feeds()