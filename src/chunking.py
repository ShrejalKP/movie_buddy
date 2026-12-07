"""Phase 2: Build atomic 1-title-per-chunk records for ChromaDB."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TITLES_PATH = ROOT / "data" / "processed" / "titles_cleaned.json"
DEFAULT_CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.json"


def _str(val: Any) -> str:
    return "" if val is None else str(val)


def _int(val: Any) -> int:
    return 0 if val is None else int(val)


def _float(val: Any) -> float:
    return 0.0 if val is None else float(val)


def _bool(val: Any) -> bool:
    return bool(val)


def build_chunk(record: dict[str, Any]) -> dict[str, Any]:
    """Convert a cleaned title record into a single atomic chunk with Chroma-safe metadata."""
    platform_groups = record.get("platform_groups") or []
    platform_groups_str = "|".join(platform_groups)

    return {
        "id": _str(record["title_id"]),
        "document": _str(record["search_text"]),
        "metadata": {
            "title_id": _str(record["title_id"]),
            "type": _str(record.get("type")),
            "title": _str(record.get("title")),
            "original_title": _str(record.get("original_title")),
            "language": _str(record.get("language")),
            "industry": _str(record.get("industry")),
            "release_year": _int(record.get("release_year")),
            "era": _str(record.get("era")),
            "runtime_min": _float(record.get("runtime_min")),
            "length_bucket": _str(record.get("length_bucket")),
            "seasons": _int(record.get("seasons")),
            "episodes": _int(record.get("episodes")),
            "binge_hours": _float(record.get("binge_hours")),
            "status": _str(record.get("status")),
            "certification_in": _str(record.get("certification_in") or "Unknown"),
            "genres": _str(record.get("genres")),
            "mood": _str(record.get("mood")),
            "themes": _str(record.get("themes")),
            "intensity": _str(record.get("intensity")),
            "watch_with": _str(record.get("watch_with")),
            "content_notes": _str(record.get("content_notes")),
            "free_to_watch": _bool(record.get("free_to_watch")),
            "platform_groups": platform_groups_str,
            "rating": _float(record.get("rating")),
            "vote_count": _int(record.get("vote_count")),
            "popularity": _float(record.get("popularity")),
            "data_as_of": _str(record.get("data_as_of")),
        },
    }


def run_phase2(
    titles_path: Path = DEFAULT_TITLES_PATH,
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
) -> dict[str, Any]:
    """Generate atomic chunks from titles_cleaned.json and save to chunks.json."""
    titles = json.loads(titles_path.read_text(encoding="utf-8"))
    chunks = [build_chunk(row) for row in titles]

    chunks_path.parent.mkdir(parents=True, exist_ok=True)
    chunks_path.write_text(
        json.dumps(chunks, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "chunks_count": len(chunks),
        "chunks_path": str(chunks_path),
    }


if __name__ == "__main__":
    summary = run_phase2()
    print(json.dumps(summary, indent=2))
