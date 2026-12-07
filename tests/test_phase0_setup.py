"""Phase 0 verification tests: folders, .gitignore, .env loading, and package imports."""
import importlib
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


def test_required_directories_exist():
    for folder in ["src", "scripts", "tests", "data", "docs", "chroma_db"]:
        assert (ROOT / folder).is_dir(), f"Missing directory: {folder}"


def test_gitignore_hides_env():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    lines = [line.strip() for line in gitignore.splitlines()]
    assert ".env" in lines, ".gitignore must explicitly ignore .env"


def test_env_example_and_env_exist():
    assert (ROOT / ".env.example").is_file()
    assert (ROOT / ".env").is_file()
    env_vals = dotenv_values(ROOT / ".env")
    assert "GROQ_API_KEY" in env_vals


def test_free_dependencies_importable_and_no_pytorch():
    for pkg in ["openpyxl", "fastembed", "chromadb", "groq", "dotenv", "fastapi", "uvicorn"]:
        importlib.import_module(pkg)

    for forbidden in ["torch", "sentence_transformers"]:
        try:
            importlib.import_module(forbidden)
            raise AssertionError(f"Forbidden heavy dependency installed: {forbidden}")
        except ImportError:
            pass
