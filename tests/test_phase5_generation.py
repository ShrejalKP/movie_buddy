"""Phase 5 verification tests: 3 scenarios for Groq generation (openai/gpt-oss-20b)."""
from types import SimpleNamespace

from src.generation import GROQ_MODEL, MAX_TOKENS, TEMPERATURE, generate_response


class _FakeCompletions:
    def __init__(self, reply: str = "Grounded pick: Chashme Baddoor", raise_err: Exception | None = None):
        self.reply = reply
        self.raise_err = raise_err
        self.last_kwargs = None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        if self.raise_err:
            raise self.raise_err
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.reply))]
        )


class _FakeGroq:
    def __init__(self, reply: str = "Grounded pick: Chashme Baddoor", raise_err: Exception | None = None):
        self.chat = SimpleNamespace(completions=_FakeCompletions(reply=reply, raise_err=raise_err))


def test_scenario_1_grounded_match_uses_gpt_oss_20b():
    fake = _FakeGroq(reply="1. **Chashme Baddoor** (Movie, 2013, Hindi)")
    out = generate_response(
        "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch",
        client=fake,
    )
    assert out["status"] == "ok"
    assert out["model"] == GROQ_MODEL == "openai/gpt-oss-20b"
    assert len(out["results"]) >= 1
    kwargs = fake.chat.completions.last_kwargs
    assert kwargs["model"] == "openai/gpt-oss-20b"
    assert kwargs["temperature"] == TEMPERATURE == 0.2
    assert kwargs["max_tokens"] == MAX_TOKENS == 500


def test_scenario_2_no_match_states_nothing_matches():
    fake = _FakeGroq()
    out = generate_response(
        "French horror series free to watch on Netflix from 1980s",
        client=fake,
    )
    assert out["status"] == "no_match"
    assert out["results"] == []
    assert "Nothing in the 3,000-title dataset matches" in out["answer"]


def test_scenario_3_groq_rate_limit_graceful_fallback():
    fake = _FakeGroq(raise_err=RuntimeError("429 Too Many Requests"))
    out = generate_response("More like Iron Man", client=fake)
    assert out["status"] == "ok"
    assert len(out["results"]) >= 1
    assert "Groq fallback" in out["answer"]
    assert "Iron Man 2" in out["answer"]
