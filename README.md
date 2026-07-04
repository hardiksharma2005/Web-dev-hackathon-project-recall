# Recall

> A full-lifecycle Cognee application — multi-hop graph reasoning, real-time memory formation, and a self-improving feedback loop — built as a Streamlit second brain.

---

## The Problem: LLMs Have Amnesia

Every conversation starts from zero. Paste in documents and the context window fills up. Try retrieval-augmented generation (RAG) and you get back chunks — but answering *"who has to pay the overage?"* requires knowing (1) that the best man covers overages and (2) who the best man is — two facts from two different files. Plain vector search returns one or the other.

**Recall** solves this by building a knowledge graph over your documents. Instead of fetching similar chunks, it traverses edges between related concepts — the way a human who read everything would reason. And because the graph lives in Cognee Cloud, not the context window, it persists across sessions, devices, and app restarts.

---

## How It Uses Cognee

Recall exercises the complete Cognee memory lifecycle — every stage, in production:

| Stage | Cognee endpoint | Recall feature |
|---|---|---|
| **add text** | `POST /api/v1/add_text` | Sidebar: paste text → Remember |
| **add file** | `POST /api/v1/add` (multipart) | Sidebar: upload `.txt` / `.md` / `.pdf` → Remember |
| **cognify** | `POST /api/v1/cognify` | Automatic after every ingest — builds the knowledge graph |
| **search** | `POST /api/v1/search` | Chat: three modes — GRAPH_COMPLETION (multi-hop graph traversal), RAG_COMPLETION (vector + LLM), CHUNKS (raw text) |
| **session memory** | `session_id` in `/api/v1/remember/entry` | Per-session chat history; switch sessions to compare conversation threads |
| **feedback loop** | `POST /api/v1/remember/entry` (QA + feedback entries) | 👍 / 👎 buttons per answer — writes QA entries and sentiment feedback; `feedback_weight` on graph edges improves future retrieval |
| **visualize (JSON)** | `GET /api/v1/datasets/{id}/graph` | Interactive agraph tab: nodes sized and coloured by `feedback_weight` |
| **visualize (D3)** | `GET /api/v1/visualize?dataset_id=UUID` | Rich tab: full self-contained D3 embed (~272 KB) |
| **forget** | `DELETE /api/v1/datasets/{id}` | Sidebar danger zone: per-dataset deletion with confirm guard |

The feedback loop doubles as the self-improvement mechanism: rating an answer updates `feedback_weight` on the graph edges that produced it, biasing future traversals toward higher-quality paths.

---

## Engineering Notes

**Wire shapes verified against the live OpenAPI spec** — every request format was confirmed before implementation:

- `/api/v1/add` is `multipart/form-data` — `files=[("data", ...)]` + `data={"datasetName": ...}`, not JSON. Sending JSON returns HTTP 409.
- `/api/v1/remember/entry` wraps the entry union under an `"entry"` key, with `session_id` as a **top-level** sibling field: `{"session_id": "...", "entry": {"type": "qa", ...}}`. Nesting `session_id` inside the entry returns HTTP 400.
- Dataset objects are camelCase (`id`, `name`, `createdAt`, `updatedAt`, `ownerId`) with no row-count fields.

**Retry policy** — `tenacity` retries on HTTP 5xx and network errors only. Client 4xx errors re-raise immediately (never retried). Three attempts, exponential backoff 1–10 s.

**Graceful degradation** — `/api/v1/memify` is absent on this tenant. `CogneeClient.memify()` returns `{"status": "unsupported", "reason": "..."}` without raising, so the `remember()` lifecycle chain completes cleanly. The `feedback_weight` mechanism via `/remember/entry` serves as the in-production self-improvement path.

**Offline test suite** — 37 mocked unit tests, zero live API calls. Covers: env validation, auth header injection, request shapes for every endpoint, retry/no-retry decision, feedback body wiring (`body["session_id"]` + `body["entry"]["type"]`), and session ID tracking across QA and feedback entries.

---

## Architecture

```
recall/
├── app.py                       # Streamlit UI — chat, graph tabs, session + dataset management
├── src/recall/
│   └── cognee_client.py         # Typed Cognee client — 9 lifecycle methods, tenacity retry
├── seed/                        # Demo source documents (Wolfpack/Hangover scenario)
│   ├── roles.md                 # Who's who — ingested by seed_demo.py
│   ├── budget.md                # Spending rules — ingested by seed_demo.py
│   ├── itinerary.md             # Timeline — ingested by seed_demo.py
│   └── expenses.md              # Weekend charges — uploaded live during demo Beat 3
├── scripts/
│   ├── seed_demo.py             # Ingest roles + budget + itinerary into vegas_demo
│   ├── reset_demo.py            # Delete vegas_demo (confirm prompt)
│   ├── lifecycle_demo.py        # CLI end-to-end lifecycle: remember → search → feedback
│   ├── smoke_test.py            # Connectivity check against live tenant
│   └── probe_read_endpoints.py  # Shape verifier — confirms graph + HTML endpoint formats
├── tests/
│   └── test_cognee_client.py    # 37 mocked unit tests
├── requirements.txt
├── .env.example
├── DEMO.md                      # Six-beat presenter walkthrough
└── README.md
```

---

## Setup (Windows)

**Prerequisites:** Python 3.11+

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and fill in all three values:

```
COGNEE_API_KEY=your_key_here
COGNEE_BASE_URL=https://tenant-<id>.aws.cognee.ai
COGNEE_TENANT_ID=<uuid>
```

**Run the offline test suite (no API calls):**

```bat
python -m pytest tests/ -v
```

All 37 tests should pass.

**Quick connectivity check against the live tenant:**

```bat
python scripts/smoke_test.py
```

---

## Run the App

```bat
.venv\Scripts\activate
streamlit run app.py
```

Opens at `http://localhost:8501`.

**Load the demo dataset (three documents, held back one for live upload):**

```bat
python scripts/seed_demo.py
```

Then open the app, select dataset `vegas_demo`, session `session-1`, and follow [DEMO.md](DEMO.md).

**Reset the demo to a clean slate:**

```bat
python scripts/reset_demo.py
```

---

## Deploy to Streamlit Community Cloud

1. Push this repo to a **public** GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io), connect the repo, and set the **App file** to `app.py`.
3. In the Streamlit Cloud dashboard, open **Settings → Secrets** and paste the three values (do **not** commit `secrets.toml`):

```toml
COGNEE_API_KEY = "your_key_here"
COGNEE_BASE_URL = "https://tenant-248baede-e416-46cf-a2e1-e65448d62254.aws.cognee.ai"
COGNEE_TENANT_ID = "248baede-e416-46cf-a2e1-e65448d62254"
```

The app reads secrets in this order: host env vars → `.env` (local only) → `st.secrets` (Streamlit Cloud). No secret ever touches the codebase.

See `.streamlit/secrets.toml.example` for a copy-pasteable template.

---

## Demo Walkthrough

See [DEMO.md](DEMO.md) — a six-beat presenter script (~10 min) covering:

1. **Cross-session recall** — prove memory survives context-window resets
2. **Multi-hop reasoning** — two facts, two files, one graph-traversal answer
3. **Live memory formation** — upload a document mid-demo; watch the answer change
4. **Graph vs. RAG** — toggle the search mode and compare answer quality
5. **Self-improving retrieval** — rate an answer and watch `feedback_weight` update
6. **Controllable forgetting** — delete the dataset, re-ask, verify it no longer knows
