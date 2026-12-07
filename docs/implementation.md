# Movie Buddy — Implementation Plan

> **Phases 0–9** derived from [`docs/problemStatement.md`](./problemStatement.md) and [`docs/architecture.md`](./architecture.md).  
> **Stack & Limits:** Python 3.11 · Free tools & free tiers only · `FastEmbed` (`BAAI/bge-small-en-v1.5`, ONNX — no PyTorch / `sentence-transformers`) · Local persistent `ChromaDB` · `Groq` free tier · Render free web service (**512 MB RAM**, **< 5s** warm response).

---

## Phase 0 — Setup

### Goal
Establish a clean, reproducible Python 3.11 workspace configured strictly with free-tier dependencies and secure secret management.

### Tasks
1. Initialize the project directory structure (`src/`, `scripts/`, `tests/`, `data/`, `docs/`, `chroma_db/`).
2. Create a Python 3.11 virtual environment and pin lightweight, free-tier dependencies in `requirements.txt` (e.g., `openpyxl`, `fastembed`, `chromadb`, `groq`, `python-dotenv`, `fastapi`/`uvicorn` or `gradio`/`streamlit` — ensuring **no PyTorch** and **no `sentence-transformers`**).
3. Create `.env.example` with `GROQ_API_KEY=` and configure `.env` locally.
4. Add `.env`, `.venv/`, `__pycache__/`, and temporary artifacts to `.gitignore` so secrets are never committed.
5. Verify local imports (`fastembed`, `chromadb`, `groq`) and confirm `GROQ_API_KEY` loads via `python-dotenv`.

### Exit Criteria
- Python 3.11 environment is active and `pip install -r requirements.txt` succeeds with zero paid packages, zero PyTorch, and zero `sentence-transformers`.
- `.env` is ignored by Git and `GROQ_API_KEY` is readable from environment variables.

---

## Phase 1 — Load and Clean the Data

### Goal
Ingest and normalize the single permitted dataset ([`data/movie_buddy_starter_3000.xlsx`](../data/movie_buddy_starter_3000.xlsx)) into clean, validated records ready for indexing and runtime lookup.

### Tasks
1. Load the `Titles` sheet (3,000 rows, 39 columns) and `Where to watch` sheet (8,886 rows, 7 columns) using `openpyxl`.
2. Normalize `certification_in`:
   - Trim whitespace and unify variants (`'UA '` and `'U/A'` -> `'UA'`).
   - Map empty/null values (1,226 rows) to `'Unknown'` (never treat as safe or unsafe).
3. Cast and validate numeric and boolean fields (`release_year`, `runtime_min`, `seasons`, `episodes`, `binge_hours`, `rating`, `vote_count`, `popularity`, `free_to_watch`, `has_plot`).
4. Filter `Where to watch` strictly to `region == 'IN'`, group by `title_id`, and aggregate `platform_group` (not raw `platform`), `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`), and `as_of` (`2026-11-21`).
5. Save the cleaned, joined dataset to a fast local artifact (e.g., `data/cleaned_titles.json`) for deterministic runtime lookups.

### Exit Criteria
- All 3,000 `Titles` rows and 8,886 `Where to watch` rows load without errors.
- Zero empty `certification_in` values remain (all mapped to `'Unknown'`), and `'UA '`/`'U/A'` are normalized to `'UA'`.
- Every `title_id` with Indian availability has grouped `platform_group`, `access_type`, and `as_of` records.

---

## Phase 2 — Chunking

### Goal
Prepare **one atomic semantic document per title (no splitting)** with flat, ChromaDB-compatible filter metadata so vector search and metadata filtering work 1-to-1 without duplicate hits or wasted memory.

### Strategy & Rationale
- **Atomic 1-to-1 Chunking (`1 title = 1 chunk`):** Do **not** split titles into fixed-size or sliding-window chunks. Across all 3,000 titles, `search_text` is **10–184 words** (median 61, p95 112; max 1,103 chars), which fits comfortably inside `BAAI/bge-small-en-v1.5`'s **512-token** limit without truncation.
- **Metadata Separation:** Keep the 8,886 `Where to watch` availability rows out of vector space (stored in metadata `platform_groups` + joined lookup) so platform names do not dilute semantic vibe similarity.

### Tasks
1. Read [`data/processed/titles_cleaned.json`](../data/processed/titles_cleaned.json) and create one atomic chunk record per title (`3,000` chunks total).
2. Set `id` to `title_id` (`m_...` or `tv_...`) and `document` to `search_text`.
3. Build a flat, ChromaDB-compatible `metadata` dictionary per chunk containing:
   - `title_id`, `type`, `title`, `original_title`, `language`, `industry`, `release_year`, `era`
   - `runtime_min`, `length_bucket`, `seasons`, `episodes`, `binge_hours`, `status`
   - `certification_in`, `genres`, `mood`, `themes`, `intensity`, `watch_with`, `content_notes`
   - `free_to_watch`, `platform_groups` (pipe-delimited string of `platform_group`s), `rating`, `vote_count`, `popularity`, `data_as_of`
4. Coerce all `None` values to ChromaDB-safe scalars (`0` / `0.0` for missing numbers such as Movie `seasons` or Series `runtime_min`; `""` for missing strings) so every metadata value is `str`, `int`, `float`, or `bool` (`EC-03`).
5. Save all 3,000 chunks to [`data/processed/chunks.json`](../data/processed/chunks.json).

### Exit Criteria
- Exactly 3,000 atomic chunks are saved in `data/processed/chunks.json`, each keyed by unique `id` (`title_id`).
- Every chunk has a non-empty `document` (`search_text`) and 100% ChromaDB-compatible scalar metadata (zero `None` or `list` values).

---

## Phase 3 — Embeddings and Vector Database

### Goal
Generate 384-dimensional ONNX embeddings offline on CPU using **FastEmbed (`BAAI/bge-small-en-v1.5`)** and persist all 3,000 chunks and metadata in a local **ChromaDB** database at [`data/chroma/`](../data/chroma/) so runtime serving fits comfortably within Render's 512 MB RAM limit with zero API keys or PyTorch.

### Chosen Stack
- **Embedding Model:** `FastEmbed` with `BAAI/bge-small-en-v1.5` (384-dim, ONNX Runtime, CPU-only, MIT licence — no PyTorch, no `sentence-transformers`, no API key).
- **Vector Database:** `ChromaDB` local persistent store at `data/chroma/` (collection `movie_buddy_titles` with cosine distance `hnsw:space = "cosine"`).

### Tasks
1. Initialize `TextEmbedding(model_name="BAAI/bge-small-en-v1.5")` via `FastEmbed` on CPU.
2. Read all 3,000 atomic chunks from [`data/processed/chunks.json`](../data/processed/chunks.json) and batch-embed their `document` (`search_text`) fields.
3. Create a local persistent `ChromaDB` client at [`data/chroma/`](../data/chroma/) and get/create the `movie_buddy_titles` collection with cosine similarity.
4. Idempotently `upsert` all 3,000 `ids`, `embeddings`, `documents`, and `metadatas` in batches so re-runs never duplicate rows (`EC-07`).
5. Run a smoke-test similarity query against `data/chroma/` in a fresh Python process to verify persistence, `count() == 3000`, and fast CPU query latency.

### Exit Criteria
- Persistent `ChromaDB` database exists at `data/chroma/` with `count() == 3000`.
- Smoke-test query returns relevant titles in under 1 second without loading PyTorch or `sentence-transformers`.

---

## Phase 4 — Retrieval

### Goal
Implement a deterministic (no-LLM) two-stage hybrid retrieval pipeline using [`data/chroma/`](../data/chroma/) (`movie_buddy_titles`) and [`data/processed/titles_cleaned.json`](../data/processed/titles_cleaned.json) that combines structured metadata filters (facts, `free_to_watch`, `runtime_min`), semantic vibe search, `"more like <title>"` similarity, and explicit zero-match filter-relaxation guidance.

### Strategy
- **Rule-Based Filter Extraction:** Parse `type`, `language`/`industry`, `era`/`release_year`, `runtime_min`/`seasons`, `free_to_watch`, `platform_group`, `intensity`, `certification_in`, `watch_with`, `content_notes` exclusions, and `"more like <title>"` without an LLM.
- **Two-Stage Hybrid Search:**
  1. **ChromaDB `where` Pre-Filter:** Push scalar/numeric/boolean filters (`type`, `language`, `era`, `release_year`, `free_to_watch`, `runtime_min`, `intensity`, `certification_in`) into `collection.query(..., n_results=50, where=...)` using `FastEmbed` (`BAAI/bge-small-en-v1.5`).
  2. **Python Post-Filter:** Filter the 50 candidates on multi-value string fields (`platform_groups`, `watch_with`, `genres`, and `content_notes` exclusions).
- **Zero-Match Fallback:** When 0 titles match, never return random/ungrounded picks; state that nothing in the 3,000-title dataset matches and run diagnostic relaxation checks to suggest which specific filter(s) to relax.

### Tasks
1. Implement `parse_query(query)` in `src/retrieval.py` for deterministic extraction of facts, `free_to_watch`, `runtime_min`, and `"more like <title>"` mode.
2. Implement **Vibe Search** + two-stage ChromaDB `where` pre-filtering and Python post-filtering.
3. Implement **`"More like <title>"`** anchor lookup (case-insensitive / `original_title` match) using the anchor's stored ChromaDB embedding and excluding the anchor `title_id`.
4. Implement **No-Match Fallback** with per-filter relaxation diagnostics.
5. Cap results at **up to 5 picks** with deduplicated India `Where to watch` (`platform_group`, `access_type`, `as_of`) and `tmdb_url`.

### Exit Criteria
- Hybrid retrieval accurately handles multi-filter + vibe queries (e.g., *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*).
- `"More like <title>"` excludes the seed title and honors additional filters.
- Zero-match queries never return random/ungrounded titles and always suggest which filter to relax.

---

## Phase 5 — Generation with Groq

### Goal
Generate concise, natural, spoiler-free recommendations using the **Groq free-tier API** (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`), strictly grounded in the retrieved dataset records with zero local LLM memory overhead on Render's 512 MB RAM.

### Model & Parameters
- **Model:** `openai/gpt-oss-20b` (Groq free tier; cloud inference uses 0 MB local RAM)
- **Temperature:** `0.2` (low-variance, factual grounding)
- **Max Tokens:** `500` (concise output, protects free-tier TPM/RPM limits and keeps latency `< 5s`)

### Tasks
1. Configure the Groq client using `GROQ_API_KEY` from `.env` (`python-dotenv`) with `model="openai/gpt-oss-20b"`, `temperature=0.2`, and `max_tokens=500`.
2. Write `SYSTEM_PROMPT` in `src/generation.py` passing **only** `RETRIEVED_CONTEXT` (up to 5 picks) and instructing the LLM to:
   - Recommend **only** titles present in `RETRIEVED_CONTEXT` (never from memory).
   - State clearly when `status == "no_match"` / `0` results and suggest which filter(s) to relax.
   - Include per pick: Title, `Movie` or `Series`, `release_year`, `language`, `runtime_min` (or `seasons`), `rating`, one-line `hook`, `"Why it matches"`, India `Where to watch` (`platform_group`, `access_type`, `as_of`), and `tmdb_url`.
   - Enforce no spoilers (only `hook` + `overview`), anti-piracy, off-topic refusal, `Unknown` certificate caution, and prompt-injection resistance.
3. Handle rate-limit errors (`429`) or missing API keys gracefully with a clean fallback so free-tier limits never crash the app.

### Exit Criteria
- Groq (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`) generates grounded responses containing all required fields for up to 5 picks.
- No outside titles, ratings, years, or platforms appear in generated text, and `429`/missing-key cases degrade gracefully.

---

## Phase 6 — Guardrails

### Goal
Enforce strict safety, dataset-only grounding, anti-piracy, spoiler-free, and prompt-injection defenses using **plain Python rules** (zero extra libraries, zero paid services) before retrieval and after LLM generation, paired with the `SYSTEM_PROMPT` rules.

### Design
- **Pre-Retrieval Input Guardrail (`check_input`):** Plain regex/keyword checks for empty/oversized input (`> 2000` chars), prompt-injection overrides, piracy/torrent/download requests, spoiler requests, and off-topic queries—blocking them before ChromaDB or Groq is called.
- **Post-LLM Output Guardrail (`check_output`):** Plain Python verification ensuring no piracy links appear, no titles are invented when `results` is empty, and `as_of` freshness is preserved.

### Tasks
1. Implement `check_input(query)` in `src/guardrails.py` for pre-retrieval validation (empty/length, prompt injection, anti-piracy, no-spoilers, off-topic).
2. Implement `check_output(answer, retrieved_results)` in `src/guardrails.py` for post-generation validation.
3. Implement `ask_movie_buddy(query)` orchestrating `check_input` -> `generate_response` -> `check_output`.
4. Add unit tests covering `EC-17`, `EC-30`, `EC-31`, `EC-32`, `EC-33`, `EC-34`, and `EC-38`.

### Exit Criteria
- Adversarial prompts (piracy, off-topic, prompt injection, spoiler requests, oversized input) are blocked deterministically before retrieval/LLM.
- Post-LLM output validation passes with zero extra libraries or paid services.

---

## Phase 7 — UI

### Goal
Serve the Stitch-designed single-page web interface ([`ui/index.html`](../ui/index.html)) via a lightweight Python `FastAPI` + `uvicorn` server ([`src/app.py`](../src/app.py)) connected end-to-end to Phase 6 (`ask_movie_buddy`), ready for Render's 512 MB RAM free tier.

### Tasks
1. Create `src/app.py` with `FastAPI`:
   - `GET /` serving `ui/index.html`
   - `GET /health` returning `{"status": "ok"}`
   - `POST /api/ask` accepting `{"query": "..."}` and returning `ask_movie_buddy(query)` (`status`, `answer`, `results`).
   - Warm up `get_embedder()` and `get_collection()` on startup so warm queries stay `< 5s`.
2. Connect `applyPrompt(promptText)` in `ui/index.html` to `POST /api/ask` via `fetch`, rendering returned `results` into the existing `renderCard` grid and displaying `answer` in `#assistant-summary` without altering the Stitch design.
3. Verify the welcome message, 4 clickable example prompts, search box, result cards, and TMDB/JustWatch footer work end-to-end.

### Exit Criteria
- `GET /` serves `ui/index.html` cleanly and `POST /api/ask` returns grounded Phase 6 responses.
- Clicking any example prompt or submitting a query renders live movie/series cards (or guardrail/no-match messages) without UI errors.

---

## Phase 8 — Testing

### Goal
Validate functional accuracy, guardrail compliance, warm response latency, and memory usage before deployment.

### Tasks
1. Create a **20-question test suite** covering:
   - Multi-filter natural-language queries (language, type, era, runtime/seasons, platform, `free_to_watch`, `certification_in`, `intensity`, `watch_with`, `content_notes` exclusions).
   - Vibe/mood/theme/plot queries and `"more like <title>"` queries.
   - No-match queries verifying filter-relaxation suggestions.
   - Guardrail tests: outside-dataset title request, piracy request, off-topic request, prompt injection, and `Unknown` certificate handling.
2. Measure warm end-to-end response latency across all test queries and verify answers arrive in **under 5 seconds**.
3. Profile peak RAM usage locally to confirm the app stays well below **512 MB RAM**.

### Exit Criteria
- **20 / 20 test questions pass** all functional and guardrail assertions.
- Warm response latency is **< 5 seconds** per query.
- Peak memory usage fits safely within the **512 MB RAM** budget.

---

## Phase 9 — Deploy on Render

### Goal
Ship Movie Buddy to a public Render free web service URL with persistent index availability, secure environment variables, and verified live performance.

### Tasks
1. Add a `render.yaml` or configure a Render Web Service (Python 3.11 runtime, free tier, 512 MB RAM).
2. Ensure the pre-built `chroma_db/` and `data/cleaned_titles.json` are included in the deployment (or built cleanly during the Render build command without exceeding memory limits).
3. Configure `GROQ_API_KEY` in Render's Environment Variables dashboard (never in Git).
4. Set the start command (e.g., `uvicorn src.app:app --host 0.0.0.0 --port $PORT`) and warm up the `FastEmbed` ONNX model on startup.
5. Smoke-test the live public Render URL with sample queries, guardrail checks, and latency measurements once warm.

### Exit Criteria
- App is live and accessible on a **public Render URL**.
- All UI elements (welcome message, 4 example prompts, cards, TMDB/JustWatch footer) work on the live URL.
- Warm queries complete in **under 5 seconds** with no out-of-memory errors.
