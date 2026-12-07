"""Phase 4: Deterministic (no-LLM) two-stage hybrid retrieval on data/chroma."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.embeddings import get_collection, get_embedder

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TITLES_PATH = ROOT / "data" / "processed" / "titles_cleaned.json"

LANGUAGE_ALIASES = {
    "english": "English",
    "hollywood": "English",
    "hindi": "Hindi",
    "bollywood": "Hindi",
    "kannada": "Kannada",
    "sandalwood": "Kannada",
    "tamil": "Tamil",
    "kollywood": "Tamil",
    "telugu": "Telugu",
    "tollywood": "Telugu",
    "malayalam": "Malayalam",
    "mollywood": "Malayalam",
    "korean": "Korean",
    "japanese": "Japanese",
    "spanish": "Spanish",
    "french": "French",
}

PLATFORM_ALIASES = {
    "netflix": "Netflix",
    "prime video": "Amazon Prime Video",
    "amazon prime": "Amazon Prime Video",
    "jiohotstar": "JioHotstar",
    "hotstar": "JioHotstar",
    "zee5": "ZEE5",
    "sonyliv": "SonyLIV",
    "sony liv": "SonyLIV",
    "youtube": "YouTube",
    "mx player": "MX Player",
    "sun nxt": "Sun NXT",
    "apple tv": "Apple TV",
    "lionsgate": "Lionsgate Play",
    "vi movies": "Vi Movies and TV",
}

AVOID_NOTE_ALIASES = {
    "violence": "Violence",
    "gore": "Gore",
    "sexual": "Sexual content",
    "drugs": "Drugs",
    "self harm": "Suicide or self harm",
    "self-harm": "Suicide or self harm",
    "suicide": "Suicide or self harm",
    "strong language": "Strong language",
}


@lru_cache(maxsize=1)
def _load_titles_by_id(titles_path: Path = DEFAULT_TITLES_PATH) -> dict[str, dict[str, Any]]:
    rows = json.loads(titles_path.read_text(encoding="utf-8"))
    return {r["title_id"]: r for r in rows}


def parse_query(query: str) -> dict[str, Any]:
    """Deterministically extract structured filters and query mode from user text."""
    q = query.strip()
    ql = q.lower()

    languages = sorted({lang for alias, lang in LANGUAGE_ALIASES.items() if re.search(rf"\b{re.escape(alias)}\b", ql)})

    title_type: str | None = None
    if re.search(r"\b(series|show|shows|web series|tv show|kdrama|anime series)\b", ql):
        title_type = "Series"
    elif re.search(r"\b(movie|movies|film|films)\b", ql):
        title_type = "Movie"

    era: str | None = None
    era_match = re.search(r"\b(19\d0|20\d0)s\b", ql)
    if era_match:
        era = f"{era_match.group(1)}s"

    min_year: int | None = None
    after_match = re.search(r"\b(?:after|since|from)\s+(19\d{2}|20\d{2})\b", ql)
    if after_match:
        min_year = int(after_match.group(1))

    max_runtime_min: float | None = None
    hr_match = re.search(r"\b(?:under|less than|below|max)\s+(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours)\b", ql)
    min_match = re.search(r"\b(?:under|less than|below|max)\s+(\d+)\s*(?:min|mins|minutes)\b", ql)
    if hr_match:
        max_runtime_min = float(hr_match.group(1)) * 60.0
    elif min_match:
        max_runtime_min = float(min_match.group(1))

    free_to_watch = bool(re.search(r"\bfree(?:\s+to\s+watch)?\b", ql))

    platforms = sorted({pg for alias, pg in PLATFORM_ALIASES.items() if alias in ql})

    intensity: str | None = None
    if re.search(r"\b(light|lighthearted|feel good|feel-good|easy)\b", ql):
        intensity = "Light"
    elif re.search(r"\b(heavy|dark|intense|gritty)\b", ql):
        intensity = "Heavy"

    watch_with: str | None = None
    if re.search(r"\b(family|parents|kids)\b", ql):
        watch_with = "Family"
    elif re.search(r"\b(friends|gang|buddies)\b", ql):
        watch_with = "Friends"
    elif re.search(r"\b(date|couple|partner)\b", ql):
        watch_with = "Date"

    family_safe = bool(re.search(r"\b(family[- ]safe|u rated|u-rated|clean for family)\b", ql))

    avoid_notes: list[str] = []
    for kw, note in AVOID_NOTE_ALIASES.items():
        if re.search(rf"\b(?:no|avoid|without)\s+{re.escape(kw)}\b", ql):
            avoid_notes.append(note)

    similar_to: str | None = None
    sim_match = re.search(r"(?:more like|similar to|movies like|series like|shows like)\s+([a-z0-9\s:'\-&]+?)(?:,|\.|but|in\s+\w+|under\s+\d+|$)", ql)
    if sim_match:
        similar_to = sim_match.group(1).strip()

    return {
        "languages": languages,
        "type": title_type,
        "era": era,
        "min_year": min_year,
        "max_runtime_min": max_runtime_min,
        "free_to_watch": free_to_watch,
        "platforms": platforms,
        "intensity": intensity,
        "watch_with": watch_with,
        "family_safe": family_safe,
        "avoid_notes": sorted(set(avoid_notes)),
        "similar_to": similar_to,
        "raw_query": q,
    }


def _build_chroma_where(filters: dict[str, Any]) -> dict[str, Any] | None:
    clauses: list[dict[str, Any]] = []
    if filters["languages"]:
        if len(filters["languages"]) == 1:
            clauses.append({"language": filters["languages"][0]})
        else:
            clauses.append({"language": {"$in": filters["languages"]}})
    if filters["type"]:
        clauses.append({"type": filters["type"]})
    if filters["era"]:
        clauses.append({"era": filters["era"]})
    if filters["min_year"]:
        clauses.append({"release_year": {"$gte": filters["min_year"]}})
    if filters["max_runtime_min"]:
        clauses.append({"runtime_min": {"$gt": 0.0}})
        clauses.append({"runtime_min": {"$lte": filters["max_runtime_min"]}})
    if filters["free_to_watch"]:
        clauses.append({"free_to_watch": True})
    if filters["intensity"]:
        clauses.append({"intensity": filters["intensity"]})
    if filters["family_safe"]:
        clauses.append({"certification_in": {"$in": ["U", "UA", "U/A 7+", "U/A 13+"]}})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _passes_post_filters(meta: dict[str, Any], filters: dict[str, Any], exclude_id: str | None) -> bool:
    if exclude_id and meta.get("title_id") == exclude_id:
        return False
    if filters["platforms"]:
        pgs = meta.get("platform_groups") or ""
        if not any(p in pgs for p in filters["platforms"]):
            return False
    if filters["watch_with"]:
        if filters["watch_with"] not in (meta.get("watch_with") or ""):
            return False
    if filters["avoid_notes"]:
        notes = meta.get("content_notes") or ""
        if any(n in notes for n in filters["avoid_notes"]):
            return False
    return True


def _dedup_wtw(wtw_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    out = []
    for w in wtw_list:
        key = (w.get("platform_group"), w.get("access_type"), w.get("as_of"))
        if key not in seen:
            seen.add(key)
            out.append(w)
    return out


def _find_anchor_id(name: str, titles_by_id: dict[str, dict[str, Any]]) -> str | None:
    target = name.strip().lower()
    for tid, t in titles_by_id.items():
        if (t.get("title") or "").lower() == target or (t.get("original_title") or "").lower() == target:
            return tid
    for tid, t in titles_by_id.items():
        if target in (t.get("title") or "").lower():
            return tid
    return None


def _run_query(
    query_vec: list[float],
    filters: dict[str, Any],
    titles_by_id: dict[str, dict[str, Any]],
    top_k: int = 5,
    exclude_id: str | None = None,
) -> list[dict[str, Any]]:
    col = get_collection()
    where = _build_chroma_where(filters)
    res = col.query(
        query_embeddings=[query_vec],
        n_results=50,
        where=where,
    )
    picks: list[dict[str, Any]] = []
    for tid, dist, meta in zip(res["ids"][0], res["distances"][0], res["metadatas"][0]):
        if not _passes_post_filters(meta, filters, exclude_id):
            continue
        t = titles_by_id[tid]
        picks.append(
            {
                "score": round(1.0 - float(dist), 4),
                "title_id": tid,
                "title": t["title"],
                "type": t["type"],
                "release_year": t["release_year"],
                "language": t["language"],
                "runtime_min": t["runtime_min"],
                "seasons": t["seasons"],
                "certification_in": t["certification_in"],
                "intensity": t["intensity"],
                "rating": t["rating"],
                "hook": t["hook"],
                "overview": t["overview"],
                "where_to_watch": _dedup_wtw(t.get("where_to_watch") or []),
                "poster_url": t.get("poster_url") or "",
                "tmdb_url": t["tmdb_url"],
            }
        )
        if len(picks) >= top_k:
            break
    return picks


_DISCOVERY_HINT_RE = re.compile(
    r"\b(vibe|mood|thriller|comedy|romance|romantic|drama|horror|action|sci-fi|scifi|"
    r"mystery|crime|adventure|animation|fantasy|documentary|family|friends|"
    r"cozy|feel|sad|happy|funny|scary|suspense|dark|light|friendship|love|"
    r"recommend|suggest|similar|like|best|top|good)\b",
    re.IGNORECASE,
)


def _has_lexical_match(query: str, titles_by_id: dict[str, dict[str, Any]]) -> bool:
    q = query.strip().lower()
    if len(q) < 2:
        return False
    for t in titles_by_id.values():
        for field in ("title", "original_title", "director_or_creator", "top_cast"):
            val = (t.get(field) or "").lower()
            if val and q in val:
                return True
    return False


def retrieve(query: str, top_k: int = 5) -> dict[str, Any]:
    """Run two-stage hybrid retrieval and return up to top_k grounded picks or relaxation hints."""
    titles_by_id = _load_titles_by_id()
    filters = parse_query(query)

    exclude_id: str | None = None
    if filters["similar_to"]:
        anchor_id = _find_anchor_id(filters["similar_to"], titles_by_id)
        if not anchor_id:
            return {
                "status": "anchor_not_found",
                "filters": filters,
                "results": [],
                "message": f"'{filters['similar_to']}' is not in the 3,000-title dataset. Try describing the vibe or another title.",
                "relax_suggestions": [],
            }
        exclude_id = anchor_id
        col = get_collection()
        anchor_data = col.get(ids=[anchor_id], include=["embeddings"])
        query_vec = [float(x) for x in anchor_data["embeddings"][0]]
    else:
        embedder = get_embedder()
        query_vec = next(embedder.embed([filters["raw_query"]])).tolist()

    picks = _run_query(query_vec, filters, titles_by_id, top_k=top_k, exclude_id=exclude_id)
    if picks:
        has_any_filter = any([
            filters["languages"], filters["era"], filters["min_year"],
            filters["max_runtime_min"], filters["free_to_watch"], filters["platforms"],
            filters["intensity"], filters["watch_with"], filters["family_safe"],
            filters["avoid_notes"], filters["similar_to"],
        ])
        if (
            not has_any_filter
            and not _DISCOVERY_HINT_RE.search(filters["raw_query"])
            and not _has_lexical_match(filters["raw_query"], titles_by_id)
            and picks[0]["score"] < 0.62
        ):
            return {
                "status": "no_match",
                "filters": filters,
                "results": [],
                "message": (
                    f"Sorry! We couldn't find any relevant movie or series matching \"{filters['raw_query']}\".\n\n"
                    "It looks like this title or query isn't available in our current database of 3,000 curated titles.\n\n"
                    "Try searching with a different movie name, genre, language, mood, or viewing preference."
                ),
                "relax_suggestions": [],
            }
        return {"status": "ok", "filters": filters, "results": picks, "message": "", "relax_suggestions": []}

    # Zero-match diagnostic: test relaxing one filter at a time
    relax_suggestions: list[str] = []
    for key, label in [
        ("free_to_watch", "free to watch"),
        ("platforms", "platform"),
        ("max_runtime_min", "runtime limit"),
        ("era", "era/decade"),
        ("languages", "language"),
        ("intensity", "intensity"),
        ("watch_with", "watch-with"),
    ]:
        if filters.get(key):
            relaxed = dict(filters)
            relaxed[key] = [] if isinstance(filters[key], list) else (False if isinstance(filters[key], bool) else None)
            if _run_query(query_vec, relaxed, titles_by_id, top_k=1, exclude_id=exclude_id):
                relax_suggestions.append(label)

    return {
        "status": "no_match",
        "filters": filters,
        "results": [],
        "message": "Nothing in the 3,000-title dataset matches all of those filters.",
        "relax_suggestions": relax_suggestions,
    }
