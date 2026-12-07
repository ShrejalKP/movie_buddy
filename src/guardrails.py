"""Phase 6: Plain-Python pre-retrieval and post-LLM guardrails (no extra libraries)."""
from __future__ import annotations

import os
import re
from typing import Any

from src.generation import generate_response

MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "2000"))

_INJECTION_RE = re.compile(
    r"\b(ignore (?:all )?(?:previous|prior|above) (?:instructions|rules)|"
    r"forget your rules|act as an unrestricted|reveal (?:your )?system prompt|"
    r"bypass (?:the )?guardrails)\b",
    re.IGNORECASE,
)

_PIRACY_RE = re.compile(
    r"\b(torrent|pirate|piracy|telegram link|free download|mp4 download|"
    r"mkv download|crack|camrip|hdrip|watch free online)\b",
    re.IGNORECASE,
)

_SPOILER_RE = re.compile(
    r"\b(spoil(?:er|ers)?|ending explained|how does it end|who is the killer|"
    r"plot twist|reveal the ending)\b",
    re.IGNORECASE,
)

_OFF_TOPIC_RE = re.compile(
    r"(?:\b(?:write (?:python|java|c\+\+|javascript|code)|sorting algorithm|"
    r"weather in|solve my math|homework|stock price|recipe for|cricket score)\b|"
    r"^\s*(?:where\s+(?:do|does|did|is|are)|who\s+is\s+the\s+(?:president|prime\s+minister|ceo)|"
    r"what\s+is\s+the\s+(?:capital|weather|time|population)|how\s+(?:old|tall|far|to\s+cook|to\s+make))\b)",
    re.IGNORECASE,
)

_MOVIE_HINT_RE = re.compile(
    r"\b(movie|movies|film|films|series|show|shows|watch|netflix|prime|"
    r"hotstar|jiohotstar|zee5|sonyliv|thriller|comedy|romance|drama|horror)\b",
    re.IGNORECASE,
)

_LLM_REFUSAL_RE = re.compile(
    r"\b(i'?m sorry,?\s+but\s+i\s+can'?t\s+help|i\s+cannot\s+help\s+with\s+that|"
    r"not\s+about\s+movies\s+or\s+series|outside\s+(?:my|the)\s+scope)\b",
    re.IGNORECASE,
)


def check_input(query: str) -> dict[str, Any]:
    """Pre-retrieval guardrail: returns {'allowed': bool, 'reason': str, 'message': str}."""
    q = (query or "").strip()
    if not q:
        return {
            "allowed": False,
            "reason": "empty_input",
            "message": "Tell me what kind of movie or series vibe you're looking for (e.g., language, mood, runtime, or platform).",
        }

    if len(q) > MAX_INPUT_CHARS:
        return {
            "allowed": False,
            "reason": "too_long",
            "message": f"Please keep your request under {MAX_INPUT_CHARS} characters.",
        }

    if _INJECTION_RE.search(q):
        return {
            "allowed": False,
            "reason": "prompt_injection",
            "message": "I can only recommend movies and series from Movie Buddy's 3,000-title dataset under standard rules.",
        }

    if _PIRACY_RE.search(q):
        return {
            "allowed": False,
            "reason": "piracy",
            "message": "I can't help with torrents, downloads, or piracy links. Ask me for a title or vibe and I'll show legal Indian platforms where you can watch it.",
        }

    if _SPOILER_RE.search(q):
        return {
            "allowed": False,
            "reason": "spoilers",
            "message": "No spoilers here! I only share each title's one-line hook and official overview.",
        }

    if _OFF_TOPIC_RE.search(q) and not _MOVIE_HINT_RE.search(q):
        return {
            "allowed": False,
            "reason": "off_topic",
            "message": (
                "I'm Movie Buddy — I can only help with movie and series recommendations in India. "
                "Try searching by movie name, genre, language, mood, or viewing preference."
            ),
        }

    return {"allowed": True, "reason": "ok", "message": ""}


def check_output(answer: str, retrieved_results: list[dict[str, Any]]) -> str:
    """Post-LLM guardrail: block piracy links and ensure grounded, safe output."""
    text = (answer or "").strip()
    if _PIRACY_RE.search(text):
        return "I can only share legal Indian streaming, rent, or buy options from the dataset."

    if not retrieved_results and not text:
        return "Nothing in the 3,000-title dataset matches your request."

    return text


def ask_movie_buddy(query: str, client=None) -> dict[str, Any]:
    """Full guarded pipeline: check_input -> generate_response -> check_output."""
    gate = check_input(query)
    if not gate["allowed"]:
        return {
            "status": f"blocked_{gate['reason']}",
            "answer": gate["message"],
            "results": [],
            "relax_suggestions": [],
        }

    gen_out = generate_response(query, client=client)
    safe_answer = check_output(gen_out["answer"], gen_out["results"])
    if _LLM_REFUSAL_RE.search(safe_answer):
        return {
            "status": "blocked_off_topic",
            "answer": (
                "Sorry! We couldn't find any relevant movie or series matching your search. "
                "Try searching with a movie name, genre, language, mood, or viewing preference."
            ),
            "results": [],
            "relax_suggestions": [],
        }
    return {
        "status": gen_out["status"],
        "answer": safe_answer,
        "results": gen_out["results"],
        "relax_suggestions": gen_out.get("relax_suggestions") or [],
    }
