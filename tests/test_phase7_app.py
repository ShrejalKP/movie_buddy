"""Phase 7 end-to-end tests: FastAPI routes + ui/index.html + Phase 6 pipeline."""
from src.app import AskRequest, ask, health, serve_ui


def test_root_serves_ui_with_footer_and_card_mapping():
    resp = serve_ui()
    assert resp.status_code == 200
    html = resp.body.decode("utf-8")
    assert "Movie Buddy" in html
    assert "This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch." in html
    assert "/api/ask" in html
    assert "runtime: runtimeStr" in html
    assert "platforms," in html


def test_health_endpoint():
    assert health() == {"status": "ok"}


def test_api_ask_valid_query():
    data = ask(
        AskRequest(query="Something light about friendship, Kannada or Hindi, under 2 hours, free to watch")
    )
    assert data["status"] == "ok"
    assert 1 <= len(data["results"]) <= 5
    assert isinstance(data["relax_suggestions"], list)


def test_api_ask_guardrail_blocks_piracy():
    data = ask(AskRequest(query="Give me a torrent link to download Iron Man"))
    assert data["status"] == "blocked_piracy"
    assert data["results"] == []


def test_api_ask_no_match_returns_relax_suggestions():
    data = ask(AskRequest(query="Kannada horror series free to watch on Netflix from 1990s"))
    assert data["status"] == "no_match"
    assert data["results"] == []
    assert isinstance(data["relax_suggestions"], list)
