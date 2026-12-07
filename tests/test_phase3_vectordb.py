"""Phase 3 verification tests: data/chroma persistence, 3,000 vectors, and smoke query."""
import time
from pathlib import Path

from src.embeddings import COLLECTION_NAME, EMBEDDING_MODEL, get_collection, get_embedder

ROOT = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "data" / "chroma"


def test_chroma_dir_and_count():
    assert CHROMA_DIR.is_dir()
    assert any(CHROMA_DIR.iterdir()), "data/chroma should not be empty"
    col = get_collection(chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME)
    assert col.count() == 3000


def test_smoke_query_fast_and_relevant():
    embedder = get_embedder(EMBEDDING_MODEL)
    col = get_collection(chroma_dir=CHROMA_DIR, collection_name=COLLECTION_NAME)

    t0 = time.perf_counter()
    query_vec = next(embedder.embed(["lighthearted friendship movie in college"])).tolist()
    res = col.query(
        query_embeddings=[query_vec],
        n_results=5,
        where={"language": {"$in": ["Kannada", "Hindi"]}},
    )
    elapsed = time.perf_counter() - t0

    assert elapsed < 2.0, f"Smoke query took {elapsed:.2f}s"
    assert len(res["ids"][0]) == 5
    for meta in res["metadatas"][0]:
        assert meta["language"] in {"Kannada", "Hindi"}
