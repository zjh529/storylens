# StoryLens

StoryLens turns an uploaded TXT or EPUB novel into an evidence-grounded map of chapters, characters, events, relationships, and narrative layers. Extracted events keep a source quote that can be opened in the chapter.

## Stack

- Next.js frontend
- FastAPI backend
- PostgreSQL
- An OpenAI-compatible chat completions API for structured extraction

## Run with Docker Compose

```bash
cp .env.example .env
```

Set `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` in `.env`, then:

```bash
docker compose up --build
```

- App: http://localhost:3000
- API health: http://localhost:8000/health

The backend container applies Alembic migrations and starts one Uvicorn worker. Do not commit `.env` or put real API keys in the repository.

## Design choices

- **Evidence first.** Events store a quote and character offsets into the chapter text. The reader scrolls that highlight into view. Relationship “read chapter” links carry the same offsets.
- **In-process jobs, no Redis.** Uploads return immediately. Processing runs as a FastAPI background task in the API process. `MAX_CONCURRENT_BOOKS` (default 2) limits how many books run at once. Each book is single-flight: a second retry or reprocess while that book is queued or running returns HTTP 409. This state is not shared across processes, so run a single worker. On startup, books left in `processing` are marked `failed` and can be resumed from the last committed chapter.
- **Duplicate uploads.** The file is hashed with SHA-256. An identical book returns HTTP 409 with the existing id. The client can open that book or send `force=true` to process another copy.
- **Entity resolution.** Exact, alias, and high-confidence rules run first. Names in the same chapter that still need a model are sent in one structured call when there is more than one.
- **Token accounting.** Each completion’s usage is stored on the chapter and rolled up on the book (input, output, total tokens, and call count). Calls that fail before a chapter commits are kept so a retry does not drop them or count finished chapters twice. The book overview shows the rollup.
- **Narrative layers.** Frame story, embedded works, and paratext stay separate. Default prompts use generic main-narrative language. Splits such as two reader roles are optional via `NARRATIVE_SEPARATED_ROLES`, not hard-coded.
- **Chapter detection.** TXT and EPUB text recognize `第X章/回/节/卷/部`, `序章` / `楔子` / `尾声`, and English `Chapter`, `Section`, `Volume`, `Part`, `Prologue`, and `Epilogue`. If no headings are found, the book is split by length and the UI says so.
- **Long chapters stay whole.** A detected chapter is one extraction unit so evidence offsets match the stored text. Splitting a long chapter and merging the model output back onto the original offsets is not enabled.

## Local development

Backend (from `backend/`, with Postgres running and `DATABASE_URL` set):

```bash
uv sync --extra dev
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Frontend (from `frontend/`):

```bash
npm install
npm run dev
```

`NEXT_PUBLIC_API_BASE_URL` defaults to `http://localhost:8000`.

Checks:

```bash
cd backend && uv run pytest && uv run ruff check && uv run mypy app
cd frontend && npm test && npm run lint && npm run typecheck
```

## Configuration

See `.env.example`. Empty values are ignored. The only secret the app needs is the LLM API key, and it stays in the environment.
