"""Phase 4 verification tests: hybrid filters, more-like-title, and zero-match fallback."""
from src.retrieval import parse_query, retrieve


def test_parse_query_extracts_facts_free_runtime():
    f = parse_query("Something light about friendship, Kannada or Hindi, under 2 hours, free to watch")
    assert f["languages"] == ["Hindi", "Kannada"]
    assert f["intensity"] == "Light"
    assert f["max_runtime_min"] == 120.0
    assert f["free_to_watch"] is True


def test_retrieve_hybrid_filters_enforced():
    out = retrieve("Something light about friendship, Kannada or Hindi, under 2 hours, free to watch", top_k=5)
    assert out["status"] == "ok"
    assert 1 <= len(out["results"]) <= 5
    for r in out["results"]:
        assert r["language"] in {"Kannada", "Hindi"}
        assert r["intensity"] == "Light"
        assert r["runtime_min"] > 0 and r["runtime_min"] <= 120.0


def test_retrieve_more_like_excludes_anchor():
    out = retrieve("more like Iron Man", top_k=5)
    assert out["status"] == "ok"
    assert all(r["title_id"] != "m_1726" for r in out["results"])


def test_retrieve_no_match_suggests_relaxation():
    out = retrieve("French horror series free to watch on Netflix from 1980s", top_k=5)
    assert out["status"] == "no_match"
    assert out["results"] == []
    assert "Nothing in the 3,000-title dataset matches" in out["message"]
