"""Phase 1 verification tests covering EC-01, EC-02, EC-04, EC-05, EC-06."""
import json
from pathlib import Path

from src.ingest import normalize_certification

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"


def test_processed_files_exist_and_counts_match():
    titles = json.loads((PROCESSED / "titles_cleaned.json").read_text(encoding="utf-8"))
    wtw = json.loads((PROCESSED / "where_to_watch_cleaned.json").read_text(encoding="utf-8"))
    dd = json.loads((PROCESSED / "data_dictionary.json").read_text(encoding="utf-8"))
    sc = json.loads((PROCESSED / "sources_and_credits.json").read_text(encoding="utf-8"))

    assert len(titles) == 3000
    assert len(wtw) == 8886
    assert len(dd) == 46
    assert len(sc) == 5


def test_certification_normalization_ec01_ec02():
    assert normalize_certification(None) == "Unknown"
    assert normalize_certification("") == "Unknown"
    assert normalize_certification("  ") == "Unknown"
    assert normalize_certification("UA ") == "UA"
    assert normalize_certification("U/A") == "UA"

    titles = json.loads((PROCESSED / "titles_cleaned.json").read_text(encoding="utf-8"))
    certs = [t["certification_in"] for t in titles]
    assert all(isinstance(c, str) and c != "" for c in certs)
    assert "UA " not in certs
    assert "U/A" not in certs
    assert certs.count("Unknown") == 1226


def test_where_to_watch_in_region_and_platform_group_ec04():
    wtw = json.loads((PROCESSED / "where_to_watch_cleaned.json").read_text(encoding="utf-8"))
    assert all(r["region"] == "IN" for r in wtw)
    assert all(r["platform_group"] for r in wtw)


def test_titles_have_hook_and_plot_ec06():
    titles = json.loads((PROCESSED / "titles_cleaned.json").read_text(encoding="utf-8"))
    assert all(t["has_plot"] is True for t in titles)
    assert all(bool(t["hook"]) for t in titles)
    assert all(bool(t["search_text"]) for t in titles)
