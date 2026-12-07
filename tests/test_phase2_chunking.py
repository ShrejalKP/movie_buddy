"""Phase 2 verification tests covering atomic chunking and EC-03 scalar metadata."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.json"


def test_chunks_count_and_unique_ids():
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    assert len(chunks) == 3000
    ids = [c["id"] for c in chunks]
    assert len(set(ids)) == 3000
    assert all(isinstance(c["document"], str) and len(c["document"]) > 0 for c in chunks)


def test_chroma_compatible_scalar_metadata_ec03():
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    allowed = (str, int, float, bool)
    for c in chunks:
        meta = c["metadata"]
        assert isinstance(meta, dict)
        for k, v in meta.items():
            assert v is not None, f"Metadata {k} is None in {c['id']}"
            assert isinstance(v, allowed), f"Metadata {k} has invalid type {type(v)} in {c['id']}"
