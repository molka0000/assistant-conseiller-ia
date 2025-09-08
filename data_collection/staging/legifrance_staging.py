import os
import json
from pathlib import Path
from datetime import datetime
import settings
from bs4 import BeautifulSoup

def clean_html_content(html_content: str) -> str:
    """
    Nettoie le contenu HTML et extrait le texte propre.
    """
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, "html.parser")
    # Supprimer les balises de surlignage <mark>
    for mark in soup.find_all("mark"):
        mark.unwrap()
    
    # Extraire le texte en préservant la structure
    text = soup.get_text(separator=" ", strip=True)
    # Nettoyer les espaces multiples
    text = " ".join(text.split())
    return text

def extract_article_content(article: dict) -> str:
    """
    Extrait et nettoie le contenu d'un article de Légifrance.
    """
    content_parts = []
    
    # Contenu principal de l'article
    if article.get("content"):
        clean_content = clean_html_content(article["content"])
        if clean_content:
            content_parts.append(clean_content)
    
    # Nota s'il existe
    if article.get("nota"):
        clean_nota = clean_html_content(article["nota"])
        if clean_nota:
            content_parts.append(f"Nota: {clean_nota}")
    
    return "\n".join(content_parts)

def generate_tags(document: dict, title: str, content_parts: list, description_parts: list) -> list:
    """
    Génère les tags basés sur le contenu du document.
    """
    tags = []
    
    # Construire le texte complet pour l'analyse
    full_text_parts = [title]
    full_text_parts.extend(content_parts)
    full_text_parts.extend(description_parts)
    
    # Ajouter la nature et autres métadonnées
    if document.get("nature"):
        full_text_parts.append(document["nature"])
    if document.get("nor"):
        full_text_parts.append(document["nor"])
    
    # Joindre tout le texte et le normaliser
    full_text = " ".join(filter(None, full_text_parts)).lower()
    
    print(f"DEBUG - Texte analysé (premiers 200 chars): {full_text[:200]}...")  # Debug
    
    # Tags bancaires spécifiques avec mots-clés étendus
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
    
    # Tags généraux basés sur la nature du document
    nature_tags = {
        "ARRETE": ["arrete", "reglementation"],
        "DECRET": ["decret", "reglementation"],
        "LOI": ["loi", "legislation"],
        "ORDONNANCE": ["ordonnance", "reglementation"],
        "CIRCULAIRE": ["circulaire", "instruction"]
    }
    
    # Ajouter les tags basés sur la nature
    nature = document.get("nature", "").upper()
    if nature in nature_tags:
        tags.extend(nature_tags[nature])
    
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
        "modification": ["modifi", "chang", "modif"],
        "creation": ["créat", "creation", "établi", "etabli"],
        "abrogation": ["abrog", "supprim", "annul"],
        "application": ["applic", "mise en œuvre", "mise en oeuvre"],
        "sanctions": ["sanction", "pénalité", "penalite", "amende"]
    }
    
    title_lower = title.lower()
    for tag, keywords in title_keywords.items():
        for keyword in keywords:
            if keyword in title_lower:
                tags.append(tag)
                break
    
    # Suppression des doublons et retour
    unique_tags = list(set(tags))
    print(f"DEBUG - Tags générés: {unique_tags}")  # Debug
    
    return unique_tags

def normalize_legifrance_document(document: dict) -> dict:
    """
    Transforme un document Légifrance brut en structure normalisée.
    """
    # Extraction du titre principal
    title = ""
    if document.get("titles") and len(document["titles"]) > 0:
        title = document["titles"][0].get("title", "")
    elif document.get("full_content", {}).get("title"):
        title = document["full_content"]["title"]
    
    # Nettoyage du titre (suppression des balises <mark>)
    title = clean_html_content(title) if title else ""
    
    # ID unique - priorité au CID puis à l'ID
    document_id = ""
    if document.get("titles") and len(document["titles"]) > 0:
        document_id = document["titles"][0].get("cid") or document["titles"][0].get("id", "")
    elif document.get("full_content", {}).get("cid"):
        document_id = document["full_content"]["cid"]
    
    # URL Légifrance (construction basée sur le CID)
    url = f"https://www.legifrance.gouv.fr/jorf/id/{document_id}" if document_id else ""
    
    # Date de publication
    date_pub = document.get("datePublication") or document.get("date", "")
    if date_pub and isinstance(date_pub, str):
        # Conversion du format ISO vers datetime si nécessaire
        try:
            date_obj = datetime.fromisoformat(date_pub.replace('Z', '+00:00'))
            date_pub = date_obj.isoformat()
        except:
            pass
    
    # Extraction du contenu complet
    content_parts = []
    description_parts = []
    
    # Notice du document
    if document.get("full_content", {}).get("notice"):
        notice = clean_html_content(document["full_content"]["notice"])
        if notice:
            description_parts.append(f"Notice: {notice}")
    
    # Visa du document
    if document.get("full_content", {}).get("visa"):
        visa = clean_html_content(document["full_content"]["visa"])
        if visa:
            description_parts.append(f"Visa: {visa}")
    
    # Articles du document
    articles_content = []
    if document.get("articles"):
        for article in document["articles"]:
            article_content = extract_article_content(article)
            if article_content:
                article_num = article.get("num", "")
                article_title = f"Article {article_num}" if article_num else "Article"
                articles_content.append(f"{article_title}: {article_content}")
    
    # Construction du contenu principal (résumé)
    if articles_content:
        content_parts.extend(articles_content[:2])  # Premiers articles pour le résumé
    
    # Description complète (tout le contenu)
    description_parts.extend(articles_content)
    
    # Catégorisation basée sur la nature du texte
    nature = document.get("nature", "").upper()
    category_mapping = {
        "ARRETE": "Arrêté",
        "DECRET": "Décret", 
        "LOI": "Loi",
        "ORDONNANCE": "Ordonnance",
        "CIRCULAIRE": "Circulaire"
    }
    category = category_mapping.get(nature, "Réglementation")
    
    # Génération des tags (fonction améliorée)
    tags = generate_tags(document, title, content_parts, description_parts)
    
    return {
        "id": document_id,
        "source": "Légifrance",
        "title": title,
        "date": date_pub,
        "url": url,
        "type": "legifrance",
        "content": "\n".join(content_parts[:500]),  # Limitation pour éviter un contenu trop long
        "description": "\n".join(description_parts),  # Contenu complet
        "category": category,
        "tags": tags,
        "nature": nature,
        "nor": document.get("nor", ""),
        "etat": document.get("etat", ""),
        "pertinent": document.get("pertinent", False),
        "nb_articles": len(document.get("articles", [])),
        "collected_at": datetime.utcnow().isoformat()
    }

def process_file(input_file: Path, output_file: Path):
    """
    Traite un fichier JSON brut Légifrance et produit un JSON nettoyé et normalisé.
    """
    print(f"🔄 Traitement du fichier: {input_file}")  # Debug
    
    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Extraction des résultats selon la structure Légifrance
    if isinstance(data, dict) and "results" in data:
        documents = data["results"]
        # Conserver les statistiques s'elles existent
        stats = data.get("statistiques", {})
    elif isinstance(data, list):
        documents = data
        stats = {}
    else:
        documents = []
        stats = {}

    print(f"📄 Nombre de documents à traiter: {len(documents)}")  # Debug

    # Normalisation de chaque document
    normalized = []
    for i, doc in enumerate(documents):
        if doc.get("pertinent", True):  # Ne traiter que les documents pertinents
            print(f"🔍 Traitement du document {i+1}/{len(documents)}")  # Debug
            normalized_doc = normalize_legifrance_document(doc)
            if normalized_doc["title"] and normalized_doc["id"]:  # Vérifier que les champs essentiels existent
                normalized.append(normalized_doc)
                print(f"✅ Document ajouté avec {len(normalized_doc['tags'])} tags")  # Debug
            else:
                print(f"❌ Document ignoré (titre ou ID manquant)")  # Debug

    # Suppression des doublons par ID
    seen = set()
    deduped = []
    for doc in normalized:
        if doc["id"] not in seen:
            seen.add(doc["id"])
            deduped.append(doc)

    # Tri par date de publication (plus récent en premier)
    deduped.sort(key=lambda x: x.get("date", ""), reverse=True)

    # Ajout des métadonnées
    result = {
        "documents": deduped,
        "metadata": {
            "total_documents": len(deduped),
            "processing_date": datetime.utcnow().isoformat(),
            "source_file": input_file.name,
            "original_stats": stats
        }
    }

    # Sauvegarde
    os.makedirs(output_file.parent, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"💾 Fichier sauvegardé: {output_file}")  # Debug

def merge_all_json(input_dir: Path, output_file: Path):
    """
    Fusionne tous les JSON stagés en un seul fichier.
    """
    all_documents = []
    all_metadata = []
    
    for file in input_dir.glob("staged_*.json"):
        with open(file, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and "documents" in data:
                all_documents.extend(data["documents"])
                all_metadata.append(data.get("metadata", {}))
            elif isinstance(data, list):
                all_documents.extend(data)

    # Suppression des doublons finaux par ID
    seen = set()
    final_documents = []
    for doc in all_documents:
        if doc["id"] not in seen:
            seen.add(doc["id"])
            final_documents.append(doc)

    # Tri final par date
    final_documents.sort(key=lambda x: x.get("date", ""), reverse=True)

    # Calcul des statistiques finales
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

    final_result = {
        "documents": final_documents,
        "metadata": {
            "total_documents": len(final_documents),
            "documents_pertinents": pertinent_count,
            "taux_pertinence": round((pertinent_count / len(final_documents) * 100), 2) if final_documents else 0,
            "categories": categories,
            "tags_populaires": dict(sorted(tags_count.items(), key=lambda x: x[1], reverse=True)[:10]),
            "merge_date": datetime.utcnow().isoformat(),
            "source_metadata": all_metadata
        }
    }

    # Sauvegarde du fichier fusionné
    os.makedirs(output_file.parent, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(final_result, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    input_dir = settings.RAW_DATA_PATH / "legifrance"
    staged_dir = settings.PROCESSED_DATA_PATH  
    os.makedirs(staged_dir, exist_ok=True)

    print("🏛️ Traitement des données Légifrance...")

    # 1️⃣ Traitement et normalisation
    processed_files = 0
    for file in input_dir.glob("*.json"):
        output_file = staged_dir / f"staged_{file.name}"
        print(f"Traitement {file} -> {output_file}")
        process_file(file, output_file)
        processed_files += 1

    if processed_files == 0:
        print("❌ Aucun fichier JSON trouvé dans le répertoire d'entrée")
    else:
        print(f"✅ {processed_files} fichier(s) traité(s)")

        # 2️⃣ Fusion finale
        merged_file = staged_dir / f"legifrance_merged_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        merge_all_json(staged_dir, merged_file)
        print(f"✅ Tous les JSON fusionnés dans {merged_file}")

        # 3️⃣ Affichage des statistiques
        with open(merged_file, "r", encoding="utf-8") as f:
            final_data = json.load(f)
            metadata = final_data.get("metadata", {})
            print(f"\n📊 Statistiques finales:")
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