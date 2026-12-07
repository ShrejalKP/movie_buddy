"""Phase 3: Generate FastEmbed BGE-small ONNX embeddings and persist to data/chroma."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from fastembed import TextEmbedding

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.json"
DEFAULT_CHROMA_DIR = ROOT / "data" / "chroma"
COLLECTION_NAME = "movie_buddy_titles"
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"


@lru_cache(maxsize=1)
def get_embedder(model_name: str = EMBEDDING_MODEL) -> TextEmbedding:
    """Return cached CPU ONNX FastEmbed model singleton."""
    return TextEmbedding(model_name=model_name)


def get_chroma_client(chroma_dir: Path = DEFAULT_CHROMA_DIR) -> chromadb.PersistentClient:
    """Return persistent ChromaDB client stored under data/chroma."""
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(chroma_dir))


def get_collection(
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
):
    """Get or create the cosine-similarity ChromaDB collection."""
    client = get_chroma_client(chroma_dir)
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def run_phase3(
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
    batch_size: int = 500,
) -> dict[str, Any]:
    """Embed all chunks with BAAI/bge-small-en-v1.5 and upsert into data/chroma."""
    chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
    embedder = get_embedder()
    collection = get_collection(chroma_dir=chroma_dir, collection_name=collection_name)

    documents = [c["document"] for c in chunks]
    ids = [c["id"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    embeddings = [vec.tolist() for vec in embedder.embed(documents, batch_size=64)]

    for start in range(0, len(ids), batch_size):
        end = start + batch_size
        collection.upsert(
            ids=ids[start:end],
            embeddings=embeddings[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end],
        )

    return {
        "embedded_count": len(ids),
        "collection_count": collection.count(),
        "collection_name": collection_name,
        "embedding_model": EMBEDDING_MODEL,
        "chroma_dir": str(chroma_dir),
    }


if __name__ == "__main__":
    summary = run_phase3()
    print(json.dumps(summary, indent=2))
