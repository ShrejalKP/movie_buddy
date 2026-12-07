"""Phase 1: Load and clean all sheets from movie_buddy_starter_3000.xlsx."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_XLSX_PATH = ROOT / "data" / "movie_buddy_starter_3000.xlsx"
DEFAULT_PROCESSED_DIR = ROOT / "data" / "processed"


def _clean_str(val: Any) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    return text if text else None


def _to_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    return int(float(val))


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return float(val)


def _to_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if val is None or val == "":
        return False
    if isinstance(val, (int, float)):
        return bool(int(val))
    return str(val).strip().lower() in {"1", "true", "yes"}


def normalize_certification(val: Any) -> str:
    """Normalize India certification; empty becomes 'Unknown'."""
    cleaned = _clean_str(val)
    if not cleaned:
        return "Unknown"
    if cleaned in {"U/A", "UA"}:
        return "UA"
    return cleaned


def _first_sentence(text: str | None) -> str | None:
    if not text:
        return None
    for sep in (". ", "! ", "? "):
        if sep in text:
            return text.split(sep, 1)[0].strip() + sep.strip()
    return text


def _sheet_to_dicts(ws) -> list[dict[str, Any]]:
    rows_iter = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows_iter)]
    records: list[dict[str, Any]] = []
    for row in rows_iter:
        if not any(cell is not None and str(cell).strip() != "" for cell in row):
            continue
        record = {
            headers[i]: (row[i] if i < len(row) else None)
            for i in range(len(headers))
            if headers[i]
        }
        records.append(record)
    return records


def clean_where_to_watch(raw_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Clean Where to watch rows and keep only region == 'IN'."""
    cleaned: list[dict[str, Any]] = []
    for row in raw_rows:
        region = _clean_str(row.get("region")) or ""
        if region.upper() != "IN":
            continue
        cleaned.append(
            {
                "title_id": _clean_str(row.get("title_id")),
                "title": _clean_str(row.get("title")),
                "platform": _clean_str(row.get("platform")),
                "platform_group": _clean_str(row.get("platform_group")),
                "access_type": _clean_str(row.get("access_type")),
                "region": "IN",
                "as_of": _clean_str(row.get("as_of")),
            }
        )
    return cleaned


def clean_titles(
    raw_rows: list[dict[str, Any]],
    wtw_by_title: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Clean Titles rows according to the Data dictionary and join IN availability."""
    cleaned: list[dict[str, Any]] = []
    for row in raw_rows:
        title_id = _clean_str(row.get("title_id"))
        overview = _clean_str(row.get("overview"))
        hook = _clean_str(row.get("hook")) or _first_sentence(overview)

        availability = wtw_by_title.get(title_id or "", [])
        platform_groups = sorted(
            {entry["platform_group"] for entry in availability if entry.get("platform_group")}
        )

        cleaned.append(
            {
                "title_id": title_id,
                "type": _clean_str(row.get("type")),
                "title": _clean_str(row.get("title")),
                "original_title": _clean_str(row.get("original_title")),
                "language": _clean_str(row.get("language")),
                "industry": _clean_str(row.get("industry")),
                "origin_country": _clean_str(row.get("origin_country")),
                "release_year": _to_int(row.get("release_year")),
                "era": _clean_str(row.get("era")),
                "runtime_min": _to_float(row.get("runtime_min")),
                "length_bucket": _clean_str(row.get("length_bucket")),
                "seasons": _to_int(row.get("seasons")),
                "episodes": _to_int(row.get("episodes")),
                "binge_hours": _to_float(row.get("binge_hours")),
                "status": _clean_str(row.get("status")),
                "certification_in": normalize_certification(row.get("certification_in")),
                "genres": _clean_str(row.get("genres")),
                "keywords": _clean_str(row.get("keywords")),
                "mood": _clean_str(row.get("mood")),
                "themes": _clean_str(row.get("themes")),
                "intensity": _clean_str(row.get("intensity")),
                "watch_with": _clean_str(row.get("watch_with")),
                "content_notes": _clean_str(row.get("content_notes")),
                "hook": hook,
                "overview": overview,
                "director_or_creator": _clean_str(row.get("director_or_creator")),
                "top_cast": _clean_str(row.get("top_cast")),
                "rating": _to_float(row.get("rating")),
                "vote_count": _to_int(row.get("vote_count")),
                "popularity": _to_float(row.get("popularity")),
                "streaming_in": _clean_str(row.get("streaming_in")),
                "free_to_watch": _to_bool(row.get("free_to_watch")),
                "watch_page_url": _clean_str(row.get("watch_page_url")),
                "poster_url": _clean_str(row.get("poster_url")),
                "tmdb_url": _clean_str(row.get("tmdb_url")),
                "imdb_url": _clean_str(row.get("imdb_url")),
                "has_plot": _to_bool(row.get("has_plot")),
                "search_text": _clean_str(row.get("search_text")),
                "data_as_of": _clean_str(row.get("data_as_of")),
                "platform_groups": platform_groups,
                "where_to_watch": availability,
            }
        )
    return cleaned


def run_phase1(
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    output_dir: Path = DEFAULT_PROCESSED_DIR,
) -> dict[str, Any]:
    """Load all 4 sheets from xlsx_path, clean them, and write JSON outputs to output_dir."""
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        raw_titles = _sheet_to_dicts(wb["Titles"])
        raw_wtw = _sheet_to_dicts(wb["Where to watch"])
        raw_dict = _sheet_to_dicts(wb["Data dictionary"])
        raw_sources = _sheet_to_dicts(wb["Sources and credits"])
    finally:
        wb.close()

    wtw_cleaned = clean_where_to_watch(raw_wtw)
    wtw_by_title: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in wtw_cleaned:
        if row["title_id"]:
            wtw_by_title[row["title_id"]].append(
                {
                    "platform_group": row["platform_group"],
                    "platform": row["platform"],
                    "access_type": row["access_type"],
                    "region": row["region"],
                    "as_of": row["as_of"],
                }
            )

    titles_cleaned = clean_titles(raw_titles, wtw_by_title)

    data_dict_cleaned = [
        {k: _clean_str(v) for k, v in row.items()} for row in raw_dict
    ]
    sources_cleaned = [
        {k: _clean_str(v) for k, v in row.items()} for row in raw_sources
    ]

    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "titles_cleaned.json": titles_cleaned,
        "where_to_watch_cleaned.json": wtw_cleaned,
        "data_dictionary.json": data_dict_cleaned,
        "sources_and_credits.json": sources_cleaned,
    }
    for filename, payload in outputs.items():
        (output_dir / filename).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return {
        "titles_count": len(titles_cleaned),
        "where_to_watch_count": len(wtw_cleaned),
        "data_dictionary_count": len(data_dict_cleaned),
        "sources_and_credits_count": len(sources_cleaned),
        "output_dir": str(output_dir),
    }


if __name__ == "__main__":
    summary = run_phase1()
    print(json.dumps(summary, indent=2))
