import concurrent.futures
import json
from pathlib import Path
from typing import Any
from entities.document import Document
from helpers.log import get_logger
from tqdm import tqdm

logger = get_logger(__name__)

def clean_metadata(metadata: dict) -> dict:
    import json
    clean = {}
    for k, v in metadata.items():
        if isinstance(v, (str, int, float, bool)):
            clean[k] = v
        elif isinstance(v, list):
            if len(v) == 0:
                continue
            clean[k] = ", ".join(map(str, v))
        elif isinstance(v, dict):
            clean[k] = json.dumps(v, ensure_ascii=False)
        else:
            continue
    return clean



class DirectoryLoader:
    """Load JSON documents from a directory (expects a list of 'documents')."""

    def __init__(
        self,
        path: Path,
        glob: str = "*_merged_*.json",
        recursive: bool = False,
        show_progress: bool = False,
        use_multithreading: bool = False,
        max_concurrency: int = 4,
    ):
        """
        Args:
            path: Path to directory.
            glob: Glob pattern to use to find JSON files. Defaults to "*.json".
            recursive: Whether to recursively search for files. Defaults to False.
            show_progress: Whether to show a progress bar. Defaults to False.
            use_multithreading: Whether to use multithreading. Defaults to False.
            max_concurrency: The maximum number of threads to use. Defaults to 4.
        """
        self.path = path
        self.glob = glob
        self.recursive = recursive
        self.show_progress = show_progress
        self.use_multithreading = use_multithreading
        self.max_concurrency = max_concurrency

    def load(self) -> list[Document]:
        """Load all documents from JSON files in the directory."""
        if not self.path.exists():
            raise FileNotFoundError(f"Directory not found: '{self.path}'")
        if not self.path.is_dir():
            raise ValueError(f"Expected directory, got file: '{self.path}'")

        docs: list[Document] = []
        items = list(self.path.rglob(self.glob) if self.recursive else self.path.glob(self.glob))

        pbar = tqdm(total=len(items)) if self.show_progress else None

        if self.use_multithreading:
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_concurrency) as executor:
                futures = [executor.submit(self.load_file, i, docs, pbar) for i in items]
                concurrent.futures.wait(futures)
        else:
            for i in items:
                self.load_file(i, docs, pbar)

        if pbar:
            pbar.close()

        return docs

    def load_file(self, doc_path: Path, docs: list[Document], pbar: Any | None) -> None:
        """Load one JSON file and append documents to the docs list."""
        if doc_path.is_file():
            try:
                logger.debug(f"Processing JSON file: {str(doc_path)}")
                with open(doc_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if "documents" not in data:
                    logger.warning(f"No 'documents' key found in {doc_path}")
                    return

                for item in data["documents"]:
                    content = item.get("content", "")
                    metadata = {k: v for k, v in item.items() if k != "content"}
                    metadata["description"] = item.get("description", "")
                    metadata["source_file"] = str(doc_path)  # garde aussi la provenance

                     # 🧹 Nettoyage des métadonnées avant de créer le Document
                    metadata = clean_metadata(metadata)


                    docs.append(Document(page_content=content, metadata=metadata))

            except Exception as e:
                logger.error(f"Error processing {doc_path}: {e}")
            finally:
                if pbar:
                    pbar.update(1)


if __name__ == "__main__":
    root_folder = Path(__file__).resolve().parent.parent.parent
    docs_path = root_folder / "docs" / "processed"

    loader = DirectoryLoader(
        path=docs_path,
        glob="*_merged_*.json",
        recursive=True,
        use_multithreading=True,
        show_progress=True,
    )

    documents = loader.load()
    print(f"Loaded {len(documents)} documents.")
