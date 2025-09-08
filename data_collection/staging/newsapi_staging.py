import os
import json
from pathlib import Path
from datetime import datetime
import settings
import re
from urllib.parse import urlparse
import hashlib

def clean_text_content(text: str) -> str:
    """
    Nettoie le contenu texte et normalise les espaces.
    """
    if not text:
        return ""
    
    # Supprimer les caractères de contrôle et espaces multiples
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    
    # Supprimer les séquences d'échappement communes
    text = text.replace('\\n', '\n').replace('\\t', ' ')
    
    # Nettoyer les caractères spéciaux problématiques
    text = re.sub(r'[^\w\s\-.,!?:;()"\'/]', '', text)
    
    return text

def extract_domain_from_url(url: str) -> str:
    """
    Extrait le domaine principal d'une URL.
    """
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        # Supprimer www. si présent
        if domain.startswith('www.'):
            domain = domain[4:]
        return domain
    except:
        return ""

def generate_newsapi_tags(article: dict, title: str, content_parts: list, description_parts: list) -> list:
    """
    Génère les tags basés sur le contenu de l'article NewsAPI (format identique à Légifrance).
    """
    tags = []
    
    # Construire le texte complet pour l'analyse
    full_text_parts = [title]
    full_text_parts.extend(content_parts)
    full_text_parts.extend(description_parts)
    
    # Ajouter les métadonnées
    if article.get('source', {}).get('name'):
        full_text_parts.append(article['source']['name'])
    if article.get('author'):
        full_text_parts.append(article['author'])
    
    # Joindre tout le texte et le normaliser
    full_text = " ".join(filter(None, full_text_parts)).lower()
    
    print(f"DEBUG - Texte analysé (premiers 200 chars): {full_text[:200]}...")  # Debug
    
    # Tags bancaires spécifiques avec mots-clés étendus (identiques à Légifrance)
    banking_tags = {
        "etablissement-credit": [
            "établissement de crédit", "banque", "établissement de crédit",
            "etablissement de credit", "institution financière", "institution financiere"
        ],
        "services-paiement": [
            "services de paiement", "paiement", "virement", "service de paiement",
            "monnaie électronique", "porte-monnaie", "carte bancaire"
        ],
        "controle-prudentiel": [
            "acpr", "autorité de contrôle prudentiel", "contrôle prudentiel",
            "supervision", "surveillance prudentielle", "ratio prudentiel"
        ],
        "investissement": [
            "entreprise d'investissement", "services d'investissement",
            "prestataire de services d'investissement", "psi", "conseils en investissement"
        ],
        "credit": [
            "crédit", "prêt", "credit", "pret", "emprunt", "financement",
            "crédit à la consommation", "crédit immobilier"
        ],
        "epargne": [
            "épargne", "livret", "pel", "epargne", "placement",
            "compte épargne", "produit d'épargne"
        ],
        "assurance": [
            "assurance", "assureur", "contrat d'assurance", "prime d'assurance",
            "assurance vie", "assurance crédit"
        ],
        "conformite": [
            "conformité", "contrôle interne", "conformite", "controle interne",
            "déontologie", "lutte anti-blanchiment", "lab", "kyc"
        ],
        "reglementation": [
            "règlement", "directive", "reglement", "norme", "prescription",
            "obligation réglementaire", "exigence réglementaire"
        ],
        "marches-financiers": [
            "marchés financiers", "marches financiers", "bourse", "valeurs mobilières",
            "instruments financiers", "amf"
        ]
    }
    
    # Tags généraux basés sur le type d'actualité
    news_tags = {
        "actualite": ["actualité", "actualite", "news", "nouvelles"],
        "analyse": ["analyse", "étude", "rapport", "enquête"],
        "interview": ["interview", "entretien", "déclaration"],
        "communique": ["communiqué", "annonce", "information"]
    }
    
    # Ajouter les tags NewsAPI généraux
    for tag, keywords in news_tags.items():
        for keyword in keywords:
            if keyword in full_text:
                tags.append(tag)
                break
    
    # Recherche des mots-clés bancaires
    tags_found = []
    for tag, keywords in banking_tags.items():
        for keyword in keywords:
            if keyword in full_text:
                tags_found.append(tag)
                print(f"DEBUG - Tag trouvé: {tag} pour mot-clé: {keyword}")  # Debug
                break  # Sortir de la boucle des mots-clés dès qu'un est trouvé
    
    tags.extend(tags_found)
    
    # Recherche de mots-clés additionnels dans le titre (plus de poids)
    title_keywords = {
        "hausse": ["hausse", "augment", "croiss"],
        "baisse": ["baisse", "diminu", "chut"],
        "nouveau": ["nouveau", "nouvelle", "inédit", "innov"],
        "crise": ["crise", "difficulté", "problème"],
        "resultats": ["résultat", "bénéfice", "chiffre"]
    }
    
    title_lower = title.lower()
    for tag, keywords in title_keywords.items():
        for keyword in keywords:
            if keyword in title_lower:
                tags.append(tag)
                break
    
    # Tags basés sur la source
    source_name = article.get('source', {}).get('name', '').lower()
    source_mapping = {
        'echos': 'les-echos',
        'tribune': 'la-tribune',
        'challenges': 'challenges',
        'capital': 'capital',
        'figaro': 'le-figaro',
        'monde': 'le-monde',
        'reuters': 'reuters',
        'bloomberg': 'bloomberg',
        'financial times': 'financial-times'
    }
    
    for key, tag in source_mapping.items():
        if key in source_name:
            tags.append(tag)
    
    # Suppression des doublons et retour
    unique_tags = list(set(tags))
    print(f"DEBUG - Tags générés: {unique_tags}")  # Debug
    
    return unique_tags

def categorize_newsapi_article(article: dict) -> str:
    """
    Catégorise un article NewsAPI selon son contenu (format identique à Légifrance).
    """
    content = f"{article.get('title', '')} {article.get('description', '')} {article.get('content', '')}".lower()
    
    # Catégories bancaires spécifiques avec pondération (identiques à Légifrance)
    categories_rules = [
        ('Arrêté', ['arrêté', 'arrete']),
        ('Décret', ['décret', 'decret']), 
        ('Loi', ['loi']),
        ('Ordonnance', ['ordonnance']),
        ('Circulaire', ['circulaire']),
        ('Crédit & Financement', ['crédit', 'prêt', 'emprunt', 'hypothèque', 'financement']),
        ('Épargne & Investissement', ['épargne', 'livret', 'assurance vie', 'placement', 'investissement', 'pel', 'cel']),
        ('Taux & Politique Monétaire', ['taux', 'euribor', 'taux directeur', 'bce', 'politique monétaire', 'inflation']),
        ('Innovation & Fintech', ['fintech', 'néobanque', 'blockchain', 'crypto', 'digital', 'mobile banking', 'api'])
    ]
    
    best_category = "Actualités Générales"
    max_score = 0
    
    for category, keywords in categories_rules:
        score = sum(1 for keyword in keywords if keyword in content)
        if score > max_score:
            max_score = score
            best_category = category
    
    return best_category

def normalize_newsapi_article(article: dict) -> dict:
    """
    Transforme un article NewsAPI brut en structure normalisée identique à Légifrance.
    """
    # Nettoyage des textes
    title = clean_text_content(article.get('title', ''))
    description = clean_text_content(article.get('description', ''))
    content = clean_text_content(article.get('content', ''))
    author = clean_text_content(article.get('author', ''))
    
    # URL et source
    url = article.get('url', '')
    
    # Gestion de la source (peut être dict ou string)
    source_data = article.get('source', {})
    if isinstance(source_data, dict):
        source_name = source_data.get('name', 'NewsAPI')
        source_id = source_data.get('id', '')
    else:
        source_name = str(source_data) if source_data else 'NewsAPI'
        source_id = ''
    
    # Date de publication avec gestion d'erreurs
    published_at = article.get('publishedAt', '')
    if published_at:
        try:
            if published_at.endswith('Z'):
                published_date_obj = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            else:
                published_date_obj = datetime.fromisoformat(published_at)
            published_at = published_date_obj.isoformat()
        except Exception as e:
            print(f"Erreur parsing date {published_at}: {e}")
            published_at = ''
    
    # ID unique plus robuste
    url_hash = hashlib.md5(url.encode()).hexdigest()[:12] if url else ''
    title_hash = hashlib.md5(title.encode()).hexdigest()[:8] if title else ''
    article_id = f"newsapi_{url_hash}_{title_hash}" if url_hash else f"newsapi_{title_hash}_{int(datetime.now().timestamp())}"
    
    # Extraction du contenu complet
    content_parts = []
    description_parts = []
    
    # Construction du contenu principal (identique à la logique Légifrance)
    if description:
        content_parts.append(description)
    if content and content != description:
        content_parts.append(content)
    
    # Description complète (tout le contenu disponible)
    if title:
        description_parts.append(f"Titre: {title}")
    if author:
        description_parts.append(f"Auteur: {author}")
    description_parts.extend(content_parts)
    
    # Catégorisation basée sur le contenu (identique à Légifrance)
    category = categorize_newsapi_article(article)
    
    # Génération des tags (fonction adaptée de Légifrance)
    tags = generate_newsapi_tags(article, title, content_parts, description_parts)
    
    # Structure de retour IDENTIQUE à normalize_legifrance_document
    return {
        "id": article_id,
        "source": source_name,
        "title": title,
        "date": published_at,
        "url": url,
        "type": "newsapi",
        "content": "\n".join(content_parts[:500]),  # Limitation identique à Légifrance
        "description": "\n".join(description_parts),  # Contenu complet identique à Légifrance
        "category": category,
        "tags": tags,
        "nature": "ARTICLE",  # Équivalent nature pour NewsAPI
        "nor": "",  # Pas de NOR pour NewsAPI
        "etat": "VIGUEUR",  # État par défaut
        "pertinent": article.get('banking_relevance_score', 50) >= 30,  # Seuil de pertinence
        "nb_articles": 1,  # Un article NewsAPI = 1 article
        "collected_at": datetime.utcnow().isoformat()
    }

def process_file(input_file: Path, output_file: Path):
    """
    Traite un fichier JSON brut NewsAPI et produit un JSON nettoyé et normalisé (format Légifrance).
    """
    print(f"Traitement du fichier: {input_file}")  # Debug
    
    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Extraction des articles selon différentes structures possibles
    if isinstance(data, list):
        articles = data
        stats = {}
    elif isinstance(data, dict):
        # Structure NewsAPI standard
        if "articles" in data:
            articles = data["articles"]
            stats = {
                "status": data.get("status", ""),
                "totalResults": data.get("totalResults", 0),
                "original_query": data.get("query", "")
            }
        else:
            # Dict avec articles directs
            articles = [data] if data.get('title') else []
            stats = {}
    else:
        articles = []
        stats = {}

    print(f"Nombre de documents à traiter: {len(articles)}")  # Debug

    # Normalisation de chaque article avec gestion d'erreurs (identique à Légifrance)
    normalized = []
    for i, article in enumerate(articles):
        if article and article.get('title') and article.get('url'):
            print(f"Traitement du document {i+1}/{len(articles)}")  # Debug
            normalized_article = normalize_newsapi_article(article)
            if normalized_article["title"] and normalized_article["id"]:  # Vérifier que les champs essentiels existent
                normalized.append(normalized_article)
                print(f"Document ajouté avec {len(normalized_article['tags'])} tags")  # Debug
            else:
                print(f"Document ignoré (titre ou ID manquant)")  # Debug

    # Suppression des doublons par ID (identique à Légifrance)
    seen = set()
    deduped = []
    for doc in normalized:
        if doc["id"] not in seen:
            seen.add(doc["id"])
            deduped.append(doc)

    # Tri par date de publication (plus récent en premier, identique à Légifrance)
    deduped.sort(key=lambda x: x.get("date", ""), reverse=True)

    # Ajout des métadonnées (structure IDENTIQUE à Légifrance)
    result = {
        "documents": deduped,  # Même nom que Légifrance
        "metadata": {
            "total_documents": len(deduped),  # Même nom que Légifrance
            "processing_date": datetime.utcnow().isoformat(),
            "source_file": input_file.name,
            "original_stats": stats
        }
    }

    # Sauvegarde
    os.makedirs(output_file.parent, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"Fichier sauvegardé: {output_file}")  # Debug

def merge_all_json(input_dir: Path, output_file: Path):
    """
    Fusionne tous les JSON stagés en un seul fichier (IDENTIQUE à Légifrance).
    """
    all_documents = []  # Même nom que Légifrance
    all_metadata = []
    
    for file in input_dir.glob("staged_*.json"):
        with open(file, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and "documents" in data:  # Même structure que Légifrance
                all_documents.extend(data["documents"])
                all_metadata.append(data.get("metadata", {}))
            elif isinstance(data, list):
                all_documents.extend(data)

    # Suppression des doublons finaux par ID (identique à Légifrance)
    seen = set()
    final_documents = []
    for doc in all_documents:
        if doc["id"] not in seen:
            seen.add(doc["id"])
            final_documents.append(doc)

    # Tri final par date (identique à Légifrance)
    final_documents.sort(key=lambda x: x.get("date", ""), reverse=True)

    # Calcul des statistiques finales (IDENTIQUE à Légifrance)
    categories = {}
    tags_count = {}
    pertinent_count = sum(1 for doc in final_documents if doc.get("pertinent", False))
    
    for doc in final_documents:
        # Comptage par catégorie
        cat = doc.get("category", "Non classé")
        categories[cat] = categories.get(cat, 0) + 1
        
        # Comptage des tags
        for tag in doc.get("tags", []):
            tags_count[tag] = tags_count.get(tag, 0) + 1

    # Structure finale IDENTIQUE à Légifrance
    final_result = {
        "documents": final_documents,  # Même nom
        "metadata": {
            "total_documents": len(final_documents),  # Même nom
            "documents_pertinents": pertinent_count,  # Même nom
            "taux_pertinence": round((pertinent_count / len(final_documents) * 100), 2) if final_documents else 0,  # Même nom
            "categories": categories,  # Même nom
            "tags_populaires": dict(sorted(tags_count.items(), key=lambda x: x[1], reverse=True)[:10]),  # Même nom
            "merge_date": datetime.utcnow().isoformat(),
            "source_metadata": all_metadata
        }
    }

    # Sauvegarde du fichier fusionné
    os.makedirs(output_file.parent, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(final_result, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    input_dir = settings.RAW_DATA_PATH / "newsapi"
    staged_dir = settings.PROCESSED_DATA_PATH  # Sous-dossier newsapi
    os.makedirs(staged_dir, exist_ok=True)

    print("Traitement des données NewsAPI...")

    # 1️⃣ Traitement et normalisation (identique à Légifrance)
    processed_files = 0
    for file in input_dir.glob("*.json"):
        output_file = staged_dir / f"staged_{file.name}"
        print(f"Traitement {file} -> {output_file}")
        process_file(file, output_file)
        processed_files += 1

    if processed_files == 0:
        print("Aucun fichier JSON trouvé dans le répertoire d'entrée")
    else:
        print(f"{processed_files} fichier(s) traité(s)")

        # 2️⃣ Fusion finale
        merged_file = staged_dir / f"newsapi_merged_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        merge_all_json(staged_dir, merged_file)
        print(f"Tous les JSON fusionnés dans {merged_file}")

        # 3️⃣ Affichage des statistiques (IDENTIQUE à Légifrance)
        with open(merged_file, "r", encoding="utf-8") as f:
            final_data = json.load(f)
            metadata = final_data.get("metadata", {})
            print(f"\nStatistiques finales:")
            print(f"   • Documents traités: {metadata.get('total_documents', 0)}")
            print(f"   • Documents pertinents: {metadata.get('documents_pertinents', 0)}")
            print(f"   • Taux de pertinence: {metadata.get('taux_pertinence', 0)}%")
            
            categories = metadata.get('categories', {})
            if categories:
                print(f"   • Répartition par catégorie:")
                for cat, count in categories.items():
                    print(f"     - {cat}: {count}")
            
            tags = metadata.get('tags_populaires', {})
            if tags:
                print(f"   • Tags les plus fréquents:")
                for tag, count in list(tags.items())[:5]:
                    print(f"     - {tag}: {count}")
            else:
                print(f"   • Aucun tag généré - vérifiez le contenu des documents")