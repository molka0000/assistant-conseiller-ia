import json
from pathlib import Path
from pymongo import MongoClient
import settings


def insert_all_merged_json_to_mongodb(base_dir: str = "docs/processed", db_name: str = "conseiller_bancaire"):
    """
    Parcourt tous les sous-dossiers de docs/processed,
    récupère les fichiers *_merged.json et les insère dans UNE SEULE collection MongoDB.
    Gère les structures différentes (articles, documents, liste brute).
    """
    client = MongoClient(settings.MONGO_URI)
    db = client[db_name]

    base_path = Path(base_dir)

    if not base_path.exists():
        print(f"❌ Le dossier {base_dir} n'existe pas.")
        return

    # 🔎 Chercher tous les fichiers *_merged.json
    merged_files = list(base_path.rglob("*_merged_*.json"))

    if not merged_files:
        print("⚠️ Aucun fichier *_merged.json trouvé.")
        return

    # ✅ Une seule collection
    collection = db["articles"]
    collection.create_index("id", unique=True)

    for file_path in merged_files:
        try:
            source = file_path.parent.name  # newsapi, legifrance, rss, etc.

            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # --- Normalisation suivant la structure ---
            if isinstance(data, dict):
                if "articles" in data:
                    articles = data["articles"]
                elif "documents" in data:
                    articles = data["documents"]
                else:
                    print(f"⚠️ Format dict inconnu dans {file_path.name}")
                    continue
            elif isinstance(data, list):
                articles = data
            else:
                print(f"⚠️ Format JSON non reconnu dans {file_path.name}")
                continue

            if not articles:
                print(f"⚠️ Aucun article trouvé dans {file_path.name}.")
                continue

            inserted_count = 0
            for article in articles:
                if not isinstance(article, dict):
                    print(f"⚠️ Ignoré car pas un dict: {article}")
                    continue

                try:
                    # 🔖 Ajouter le champ `source` si pas déjà présent
                    if "source" not in article:
                        article["source"] = source

                    collection.insert_one(article)
                    inserted_count += 1
                except Exception as e:
                    if "duplicate key error" in str(e):
                        continue
                    else:
                        print(f"❌ Erreur insertion article {article.get('id', '??')}: {e}")

            print(f"✅ {inserted_count} nouveaux articles insérés depuis {source}.")
        
        except Exception as e:
            print(f"❌ Erreur avec le fichier {file_path}: {e}")

    print(f"📊 Total final dans la collection articles: {collection.count_documents({})}")


if __name__ == "__main__":
    insert_all_merged_json_to_mongodb()
