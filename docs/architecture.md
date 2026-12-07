# Movie Buddy — System Architecture

> **Split into Offline Ingestion (build-time indexing) and Online Retrieval & Generation (runtime serving)**  
> Derived from [`docs/problemStatement.md`](./problemStatement.md).

---

## 1. High-Level Architecture

Movie Buddy separates heavy data preparation and embedding generation (**Offline Ingestion**) from low-latency user query handling (**Online Retrieval**). This split is essential to stay within the **512 MB RAM** limit of a Render free web service and meet the **under 5 seconds** warm response target using **only free tools**.

```mermaid
flowchart LR
    subgraph Offline["Offline Ingestion (Build and Prep)"]
        XLSX["Excel Dataset<br/>data/movie_buddy_starter_3000.xlsx"]
        CLEAN["Load and Clean<br/>Normalize and Join Sheets"]
        EMB_OFF["FastEmbed ONNX<br/>BAAI/bge-small-en-v1.5"]
        CHROMA["Local Persistent<br/>ChromaDB"]
        XLSX --> CLEAN
        CLEAN --> EMB_OFF
        EMB_OFF --> CHROMA
    end

    subgraph Online["Online Retrieval and Generation (Render 512 MB RAM)"]
        USER["User Query<br/>Web Chat UI"]
        GUARD_IN["Input Guardrails<br/>Off-topic / Piracy / Injection"]
        PARSE["Query and Filter<br/>Extractor"]
        EMB_ON["FastEmbed ONNX<br/>Query Embedding"]
        RET["Hybrid Retrieval<br/>Metadata Filter + Vector Search"]
        GROQ["Groq Free-Tier LLM<br/>Grounded Generation"]
        GUARD_OUT["Output Guardrails<br/>Dataset and Spoiler Check"]
        CARDS["Result Cards UI<br/>Up to 5 Picks + Footer"]

        USER --> GUARD_IN
        GUARD_IN --> PARSE
        PARSE -->|"Vibe or Similar Query"| EMB_ON
        EMB_ON --> RET
        PARSE -->|"Structured Filters"| RET
        CHROMA -.->|"Top-K Candidates"| RET
        RET --> GROQ
        GROQ --> GUARD_OUT
        GUARD_OUT --> CARDS
    end
```

---

## 2. Offline Ingestion Pipeline

The offline pipeline runs during setup/build (Phases 1–3) to transform the static Excel workbook into a persistent vector index and structured metadata store. **No external APIs or scraping are used.**

```mermaid
flowchart TD
    SRC["Source Workbook<br/>movie_buddy_starter_3000.xlsx"]
    S1["Read Titles Sheet<br/>3,000 rows, 39 columns"]
    S2["Read Where to watch Sheet<br/>8,886 rows, region = IN"]

    C1["Normalize Certificates<br/>Empty becomes Unknown<br/>UA trailing space and U/A become UA"]
    C2["Validate Numeric and Bool Fields<br/>release_year, runtime_min, seasons<br/>binge_hours, rating, free_to_watch"]
    C3["Aggregate Streaming Data<br/>Group by title_id using platform_group<br/>Keep access_type and as_of"]
    JOIN["Join Titles + Availability<br/>Attach IN streaming options per title_id"]

    DOC["Prepare Vector Documents<br/>Document text = search_text<br/>ID = title_id"]
    META["Attach Filter Metadata<br/>type, language, industry, era, year<br/>length_bucket, intensity, watch_with<br/>certification_in, content_notes, free_to_watch<br/>platform_group, rating, popularity"]

    EMBED["Generate Embeddings<br/>FastEmbed (BAAI/bge-small-en-v1.5, ONNX)<br/>No PyTorch / No sentence-transformers"]
    STORE["Persist to ChromaDB<br/>Local persistent directory"]

    SRC --> S1
    SRC --> S2
    S1 --> C1
    C1 --> C2
    C2 --> JOIN
    S2 --> C3
    C3 --> JOIN
    JOIN --> DOC
    DOC --> EMBED
    JOIN --> META
    META --> STORE
    EMBED --> STORE
```

### 2.1 Data Cleaning & Normalization Rules
- **Single Source of Truth:** Only [`data/movie_buddy_starter_3000.xlsx`](../data/movie_buddy_starter_3000.xlsx) is ingested.
- **Certificate Handling (`certification_in`):**
  - Trim whitespace and unify formatting variants (e.g., `'UA '` and `'U/A'` -> `'UA'`).
  - Map empty/null values (1,226 titles) to `'Unknown'`. Never treat `'Unknown'` as safe or unsafe.
- **Platform Normalization (`Where to watch`):**
  - Filter strictly to `region == 'IN'`.
  - Use `platform_group` (not raw `platform`) for clean filtering (e.g., `Netflix`, `Amazon Prime Video`, `JioHotstar`, `ZEE5`, `SonyLIV`, `YouTube`, `Prime Video add on`).
  - Retain `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`) and `as_of` (`2026-11-21`) per title for display and freshness transparency.
- **Embedding Input:** Use the pre-built `search_text` column directly (all 3,000 rows have `has_plot = 1`).
- **Embedding Model:** `FastEmbed` running `BAAI/bge-small-en-v1.5` via ONNX Runtime—lightweight enough to run on CPU within free-tier memory limits without PyTorch or `sentence-transformers`.
- **Storage:** Local persistent `ChromaDB` storing embeddings, `search_text`, and scalar/list metadata for pre-filtering, paired with a lightweight local lookup (e.g., JSON/SQLite or Chroma metadata) for full display fields (`hook`, `overview`, `tmdb_url`, `poster_url`, and grouped `Where to watch` rows).

---

## 3. Online Retrieval & Generation Pipeline

At runtime (Phases 4–7), every user message passes through input guardrails, query understanding, hybrid retrieval against the persistent `ChromaDB` index, and strictly grounded generation on the Groq free tier.

```mermaid
flowchart TD
    IN["User Message<br/>Natural Language Request"]
    G_IN{"Input Guardrails<br/>Check Intent"}

    R_OFF["Decline Politely<br/>Not about movies or series"]
    R_PIR["Refuse Piracy<br/>Suggest legal Indian platforms"]
    R_INJ["Ignore Rule Override<br/>Enforce system guardrails"]

    PARSE["Extract Filters and Vibe<br/>language, type, era, length, platform<br/>free_to_watch, certificate, intensity<br/>avoid content_notes, watch_with"]

    MODE{"Query Mode?"}
    SIM["More Like Title<br/>Lookup anchor title_id<br/>Reuse anchor embedding / search_text<br/>Exclude anchor from results"]
    VIBE["Vibe / Plot Search<br/>Embed query via FastEmbed<br/>BAAI/bge-small-en-v1.5 ONNX"]

    FILTER["ChromaDB Hybrid Query<br/>Apply metadata where-filters<br/>+ cosine similarity top-K"]

    CHECK{"Any Matches Found?"}
    RELAX["No-Match Response<br/>State nothing matches<br/>Suggest which filter to relax"]

    RANK["Select Up to 5 Picks<br/>Attach Where-to-Watch in IN<br/>platform_group, access_type, as_of"]
    LLM["Groq Free-Tier LLM<br/>Generate why it matches<br/>Use only hook + overview (no spoilers)"]

    G_OUT{"Output Guardrails<br/>All title_ids in dataset?<br/>No invented metadata?"}
    UI["Render Result Cards<br/>Title, Type, Year, Language, Runtime/Seasons<br/>Rating, Hook, Why, Where to Watch, TMDB Link<br/>+ TMDB and JustWatch Footer"]

    IN --> G_IN
    G_IN -->|"Off-topic"| R_OFF
    G_IN -->|"Piracy or Torrents"| R_PIR
    G_IN -->|"Prompt Injection"| R_INJ
    G_IN -->|"Valid Movie or Series Query"| PARSE

    PARSE --> MODE
    MODE -->|"More like X"| SIM
    SIM --> FILTER
    MODE -->|"Mood, Theme, or Plot"| VIBE
    VIBE --> FILTER

    FILTER --> CHECK
    CHECK -->|"0 results"| RELAX
    CHECK -->|"1 or more results"| RANK
    RANK --> LLM
    LLM --> G_OUT
    G_OUT -->|"Verified"| UI
```

### 3.1 Query Understanding & Hybrid Filtering
- **Structured Filters:** Extracted from the user prompt and mapped to dataset columns:
  - `language` / `industry` (e.g., Kannada, Hindi, Tamil, Telugu, Malayalam, English, Korean, Japanese, Spanish, French)
  - `type` (`Movie` or `Series`)
  - `era` or `release_year`
  - Length (`runtime_min`, `length_bucket`, `seasons`, `binge_hours`)
  - `platform_group` and `free_to_watch` / `access_type`
  - `certification_in` (respecting `Unknown` as unverified, never auto-safe)
  - `intensity` (`Light`, `Medium`, `Heavy`)
  - `content_notes` exclusions (e.g., avoid Violence, Gore, Sexual content, Drugs, Suicide or self harm, Strong language, Adults only)
  - `watch_with` (`Alone`, `Friends`, `Family`, `Date`)
- **Semantic Vibe Search:** Queries are embedded at runtime with the same `FastEmbed` `BAAI/bge-small-en-v1.5` ONNX model used offline so vector spaces match exactly.
- **`"More like <title>"` Mode:** Resolves the referenced title inside the 3,000-title dataset, uses its stored embedding/plot to retrieve nearest neighbors, applies any additional user filters, and excludes the seed title itself.
- **No-Match Fallback:** If strict filtering returns zero candidates, the system reports that no title in the 3,000-title dataset matches all criteria and identifies which constraint(s) to relax (e.g., runtime, `free_to_watch`, or specific platform).

### 3.2 Guardrails & Grounded Generation
- **Strict Grounding:** The Groq LLM receives *only* the retrieved candidate records (up to 5 picks) and is prohibited from adding outside titles, ratings, years, or platforms.
- **Anti-Piracy:** Requests for downloads, torrents, or free links to paid titles are refused and redirected to legal Indian platforms.
- **No Spoilers:** Descriptions are restricted to the dataset's `hook` and `overview`.
- **Prompt-Injection & Domain Defense:** System instructions cannot be overridden by user messages; non-movie/series requests are politely declined.
- **Secrets Management:** `GROQ_API_KEY` is loaded from `.env` (local) or Render environment variables and is never committed to version control.

---

## 4. UI & Deployment Architecture (Render Free Tier)

```mermaid
flowchart LR
    subgraph Client["Browser UI"]
        W["Welcome Message<br/>+ 4 Example Prompts"]
        CHAT["Chat Input Box"]
        RES["Recommendation Cards<br/>Max 5 Picks + TMDB Links"]
        FTR["Attribution Footer<br/>TMDB + JustWatch Notice"]
        W --> CHAT
        CHAT --> RES
        RES --> FTR
    end

    subgraph Render["Render Free Web Service (512 MB RAM, Python 3.11)"]
        APP["Web App Server<br/>FastEmbed ONNX + ChromaDB"]
        ENV[".env / Env Vars<br/>GROQ_API_KEY"]
        ENV --> APP
    end

    GROQ_API["Groq Free-Tier API<br/>Inference"]

    Client -->|"HTTP Request"| APP
    APP -->|"JSON Cards"| Client
    APP -->|"HTTPS Prompt"| GROQ_API
    GROQ_API -->|"Grounded Reply"| APP
```

### Memory & Latency Considerations
- **512 MB RAM Budget:** Avoiding PyTorch and `sentence-transformers` in favor of `FastEmbed` (`BAAI/bge-small-en-v1.5` ONNX) keeps model memory small; `ChromaDB` runs embedded from disk; LLM inference is offloaded to Groq's free-tier API.
- **Under 5s Warm Latency:** Pre-building the `ChromaDB` index offline avoids ingestion overhead at startup. Once the Render service is warm and the ONNX model is loaded in memory, a single query requires one fast local embedding, one ChromaDB top-K lookup, and one Groq API call.
- **Required Footer:** Every UI view must display:
  > `This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.`
