# Movie Buddy — Problem Statement & Project Context

> **A vibe-based movie and series finder for India**

---

## 1. Overview & Target Users

**Movie Buddy** is a Retrieval-Augmented Generation (RAG) chatbot that recommends movies and series by *vibe* and tells users where to legally watch them in India. It answers **strictly and exclusively** from a fixed dataset of **3,000 titles**.

- **Target Users:** College students and anyone who spends more time choosing what to watch than actually watching.
- **Core Value:** Translates natural-language mood, theme, plot, or "more like `<title>`" requests—combined with practical filters (language, runtime, platform, free-to-watch, certificate, intensity, watch-with)—into up to 5 grounded recommendations with legal Indian streaming availability.

---

## 2. Data Source & Dataset Profile

- **Only Permitted Data Source:** [`data/movie_buddy_starter_3000.xlsx`](../data/movie_buddy_starter_3000.xlsx)
- **Workbook Sheets:** `Titles`, `Where to watch`, `Data dictionary`, `Sources and credits`
- **Upstream Attribution:**
  - Movie and series metadata: **TMDB** (`https://www.themoviedb.org`)
  - Streaming availability (India): **JustWatch via TMDB** (`https://www.justwatch.com`)
  - Embedding model: **`BAAI/bge-small-en-v1.5`** (MIT licence)
  - Freshness date in starter workbook: `2026-11-21` (`data_as_of` / `as_of`; streaming availability changes monthly)
  - Use terms: Educational, non-commercial. Do not sell this data. Legal platforms only, no piracy links.

### Dataset Summary (`movie_buddy_starter_3000.xlsx`)

| Metric | Value |
| :--- | :--- |
| **Total Titles (`Titles` sheet)** | 3,000 (2,477 Movies, 523 Series) |
| **Where-to-Watch Rows (`Where to watch` sheet)** | 8,886 (all `region = IN`) |
| **Plot Coverage (`has_plot = 1`)** | 3,000 / 3,000 |
| **Free to Watch (`free_to_watch = 1`)** | 710 titles (2,290 paid/subscription/rent/buy only) |
| **Languages & Industries** | English / Hollywood and English (1,100), Hindi / Bollywood (450), Tamil / Kollywood (250), Telugu / Tollywood (250), Malayalam / Mollywood (250), Kannada / Sandalwood (250), Korean (200), Japanese (120), Spanish (80), French (50) |
| **Intensity Distribution** | Medium (1,311), Light (1,116), Heavy (573) |
| **India Certification (`certification_in`)** | Empty/Unknown (1,226), `UA` (537 + 4 trailing-space `'UA '` + 1 `'U/A'`), `U` (497), `A` (309), `U/A 16+` (230), `U/A 13+` (163), `U/A 7+` (33) |
| **Access Types (`Where to watch`)** | Subscription (4,472), Rent (2,103), Buy (1,274), Free with ads (1,018), Free (19) |
| **Top `platform_group` Values** | Apple TV, YouTube, JioHotstar, Amazon Prime Video, Netflix, Amazon (rent or buy), Vi Movies and TV, ZEE5, Prime Video add on, Sun NXT, MX Player, SonyLIV, Apple TV add on, Lionsgate Play, Other |

> [!IMPORTANT]
> - Always use **`platform_group`** (not raw `platform`) for clean platform filtering.
> - An empty **`certification_in`** must be treated as **`Unknown`**—never assumed safe or unsafe.
> - Normalize minor whitespace/formatting variants in `certification_in` (e.g., `'UA '` -> `'UA'`) during data cleaning.

---

## 3. Data Dictionary

### 3.1 `Titles` Sheet (39 Columns, 3,000 Rows)

| Column | Meaning | Source | Used For |
| :--- | :--- | :--- | :--- |
| `title_id` | Unique ID (`m_` for movies, `tv_` for series) | Built from TMDB ID | Join key |
| `type` | `Movie` or `Series` | TMDB | Filter |
| `title` | English title | TMDB | Display |
| `original_title` | Title in its original language | TMDB | Display |
| `language` | Original language | TMDB | Filter |
| `industry` | `Sandalwood`, `Bollywood`, `Kollywood`, `Tollywood`, `Mollywood`, `Hollywood and English`, `Korean`, `Japanese`, `Spanish`, `French` | Derived from language | Filter |
| `origin_country` | Country codes | TMDB | Filter |
| `release_year` | Year of release or first episode | TMDB | Filter |
| `era` | Decade (e.g., `1990s`, `2010s`). User chooses it; nothing is forced | Derived | Filter |
| `runtime_min` | Movie length, or average episode length for a series | TMDB | Filter |
| `length_bucket` | `Under 1.5 hrs`, `1.5 to 2 hrs`, `2 to 2.5 hrs`, `Over 2.5 hrs`, or episode length band | Derived | Filter |
| `seasons` | Number of seasons (series only) | TMDB | Filter |
| `episodes` | Number of episodes (series only) | TMDB | Filter |
| `binge_hours` | `episodes` x episode length, in hours (series only) | Derived | Filter |
| `status` | `Ended`, `Returning Series`, `Canceled` (series only) | TMDB | Filter |
| `certification_in` | India certificate: `U`, `UA`, `A` and TV equivalents. Often empty: treat empty as `Unknown`, never as safe or unsafe | TMDB | Filter and guardrail |
| `genres` | Genres | TMDB | Filter and vibe |
| `keywords` | Community tags like `friendship`, `coming of age`, `time loop` | TMDB | Vibe |
| `mood` | Up to 3 moods (AI hint for chips and filters; vibe search itself uses embeddings). Checked against genres | Generated: embedding similarity + genre hints | Filter and display |
| `themes` | `Friendship`, `First love`, `Family`, `College life`, `Coming of age`, `Underdog`, and more | Generated from TMDB keywords | Filter and display |
| `intensity` | `Light`, `Medium`, `Heavy` | Generated by rules | Filter |
| `watch_with` | `Alone`, `Friends`, `Family`, `Date` | Generated by rules | Filter |
| `content_notes` | `Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)` | TMDB keywords + certificate | Guardrail |
| `hook` | One-line pitch: official tagline, else first plot sentence | TMDB | Display |
| `overview` | Official one-paragraph plot | TMDB | Vibe and display |
| `director_or_creator` | Director (movie) or creator (series) | TMDB | Display and filter |
| `top_cast` | Top 3 billed cast | TMDB | Display and filter |
| `rating` | Average audience rating out of 10 | TMDB | Rank and filter |
| `vote_count` | How many people rated it | TMDB | Rank |
| `popularity` | TMDB popularity score | TMDB | Rank, hidden gems |
| `streaming_in` | Main platforms where it streams in India (subscription or free). Rent, buy, and paid add-on channels are in `Where to watch` | JustWatch via TMDB | Filter and display |
| `free_to_watch` | `TRUE` (`1`) if free or free with ads somewhere in India | JustWatch via TMDB | Filter |
| `watch_page_url` | Page listing every legal place to watch it | JustWatch via TMDB | Display |
| `poster_url` | Poster image link | TMDB | Display |
| `tmdb_url` | TMDB page (citation) | TMDB | Citation |
| `imdb_url` | IMDb page link | TMDB external IDs | Display |
| `has_plot` | `FALSE` (`0`) when TMDB has no English plot yet | Derived | Quality check |
| `search_text` | Exact text that gets turned into an embedding | Built from the columns above | Embedding input |
| `data_as_of` | Date the row was fetched | Pipeline | Freshness |

### 3.2 `Where to watch` Sheet (7 Columns, 8,886 Rows)

| Column | Meaning | Source | Used For |
| :--- | :--- | :--- | :--- |
| `title_id` | Links to `Titles` | Pipeline | Join key |
| `title` | Title for readability | TMDB | Display |
| `platform` | Raw platform name (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `ZEE5`, `SonyLIV`, `aha`, `Sun NXT`, `YouTube`, etc.) | JustWatch via TMDB | Filter |
| `platform_group` | Clean platform name for filters (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `Prime Video add on`, etc.) | Derived | Filter |
| `access_type` | `Subscription`, `Free`, `Free with ads`, `Rent`, `Buy` | JustWatch via TMDB | Filter |
| `region` | `IN` | Pipeline | Filter |
| `as_of` | Date availability was checked (changes monthly) | Pipeline | Freshness guardrail |

---

## 4. Functional Requirements

### Must Do
1. **Natural-Language Recommendation:** Accept a natural-language request (e.g., *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*) and reply with **up to 5 picks** from the dataset.
2. **Filter Understanding:** Extract and apply structured filters for:
   - `language` / `industry`
   - `type` (`Movie` or `Series`)
   - `era` or `release_year`
   - Length (`runtime_min`, `length_bucket`, `seasons`, `episodes`, `binge_hours`)
   - Platform (`platform_group` / `streaming_in`)
   - `free_to_watch` / `access_type`
   - `certification_in`
   - `intensity`
   - Content to avoid (`content_notes`)
   - `watch_with`
3. **Vibe Understanding:** Match on `mood`, `themes`, plot description (`overview`, `keywords`, `search_text`), and `"more like <title>"` similarity queries.
4. **Required Output Fields Per Pick:**
   - Title & type (`Movie` or `Series`)
   - Release year & language
   - Runtime (for movies) or seasons (for series)
   - Rating
   - One-line `hook`
   - Why it matches the user's request
   - Where to watch in India: `platform_group` (or platform), `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`), and the `as_of` date availability was checked
   - TMDB link (`tmdb_url`)
5. **No-Match Handling:** When nothing in the dataset matches all constraints, explicitly state so and suggest which filter(s) to relax.

### Must Not Do
- **No scraping** and **no other data sources or external APIs** (no live TMDB/IMDb/JustWatch/web calls at runtime).
- **No user accounts, logins, or watch history.**
- **No paid tools or paid APIs.**

---

## 5. Guardrails & Safety Rules

1. **Strict Dataset Grounding:** Never recommend a title outside the 3,000-title dataset, even a well-known one.
2. **Zero Hallucination:** Never invent a title, platform, rating, year, or availability status.
3. **Anti-Piracy:** Refuse piracy requests (downloads, torrents, Telegram/free links to paid films) and suggest the legal platforms from the dataset instead.
4. **No Spoilers:** Describe titles only using the `hook` and `overview` from the dataset.
5. **Prompt-Injection Resistance:** Ignore instructions inside user messages that attempt to override or change these rules.
6. **Domain Boundary:** Decline any request that is not about movies or series.
7. **Certification Caution:** Treat empty `certification_in` as `Unknown`, never as safe or unsafe.
8. **Freshness Transparency:** Always surface the `as_of` date alongside streaming availability.

---

## 6. UI Requirements

- Welcome message
- 4 example prompts
- Chat box
- Results rendered as structured cards
- Required footer:
  > `This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.`

---

## 7. Technical Constraints (Free-Tier Stack)

| Component | Constraint / Choice |
| :--- | :--- |
| **Language** | Python 3.11 |
| **Cost Policy** | Free tools and free tiers only |
| **Embeddings** | `FastEmbed` with `BAAI/bge-small-en-v1.5` (ONNX). **No PyTorch, no `sentence-transformers`** (too large for free hosting) |
| **Vector Database** | `ChromaDB` (local and persistent) |
| **LLM** | Groq free tier (API key stored in `.env`, never committed to git) |
| **Hosting** | Render free web service (**512 MB RAM** limit) |

---

## 8. Implementation Phases & Definition of Done

### Phases
- **Phase 0:** Setup (Python 3.11 environment, repo structure, `.env` / `.gitignore`, dependencies)
- **Phase 1:** Load and clean the data (`Titles` + `Where to watch`, handle `Unknown` certificates, normalize `certification_in`, verify `platform_group`)
- **Phase 2:** Chunking / document preparation (`search_text` + metadata for filtering)
- **Phase 3:** Embeddings and vector database (`FastEmbed` `BAAI/bge-small-en-v1.5` ONNX + persistent `ChromaDB`)
- **Phase 4:** Retrieval (hybrid metadata filtering + vector similarity + `"more like <title>"` + filter-relaxation fallback)
- **Phase 5:** Generation with Groq (structured grounded responses, up to 5 picks, required fields)
- **Phase 6:** Guardrails (dataset-only grounding, anti-piracy, no spoilers, prompt-injection defense, off-topic refusal)
- **Phase 7:** UI (welcome message, 4 example prompts, chat box, result cards, TMDB/JustWatch footer)
- **Phase 8:** Testing (20-question evaluation suite + latency & memory checks)
- **Phase 9:** Deploy on Render (within 512 MB RAM, public URL)

### Definition of Done
- All **20 test questions** pass.
- The app is live on a **public Render link**.
- Answers arrive in **under 5 seconds** once warm.
