# StoryLens V1 Architecture

## Scope

StoryLens V1 turns uploaded TXT or EPUB novels into an evidence-grounded map of chapters, characters, events, relationships, and character timelines. It extracts factual story information only. Chat, RAG, vector search, literary criticism, agent frameworks, distributed queues, and graph databases are intentionally outside V1.

## System shape

```text
Browser / Next.js
        |
        | REST + status polling
        v
FastAPI monolith
  |-- upload and read APIs
  |-- parser (TXT / EPUB -> ParsedBook)
  |-- structured LLM extraction (Pydantic)
  |-- entity resolution (rules first, LLM only when ambiguous)
  `-- background book-processing pipeline
        |
        v
PostgreSQL
```

The backend remains one deployable service, but its API, parsing, LLM, entity-resolution, persistence, and orchestration concerns are separate Python modules. An OpenAI-compatible client sits behind `LLMService`; routes never call a model provider directly.

V1 uses FastAPI in-process background tasks so uploads return immediately. This is deliberately simple, but tasks are not durable across process restarts. The processing interface is kept isolated so a durable worker can replace it later without changing the REST contract.

Book jobs stay in the API process. There is no Redis or external queue. An `asyncio.Semaphore` (`MAX_CONCURRENT_BOOKS`, default 2) caps how many books run at once, and each book is single-flight: a second retry or reprocess while that book is queued or running returns HTTP 409. The semaphore and the in-flight set are process-local, so the API is run as one worker. On startup, novels still marked `processing` are marked `failed` and can be resumed.

Each completion's token usage is stored on the chapter that committed it. Calls that fail before that commit are kept as overhead on the novel. The book total is the sum of chapter usage, synthesis usage, and overhead, so a retry does not count finished chapters again. A SHA-256 of the upload is stored on the novel; an identical file returns HTTP 409 with the existing book unless the client sends `force=true`.

Ambiguous character names in one chapter are sent to the model together when more than one name still needs a decision. Prompts describe a generic main narrative. Book-specific role splits are optional configuration (`NARRATIVE_SEPARATED_ROLES`), not part of the default prompt. A detected chapter is extracted as one unit so evidence offsets stay aligned with the stored text.

### Entity resolution policy

Cross-chapter character resolution is deliberately conservative. Names are Unicode-normalized before exact canonical and alias matching. Automatic heuristic merges are limited to high-confidence cases such as removable honorifics, a shared explicit title plus one-token name expansion, or a non-generic Chinese surname prefix. Merely sharing a surname, role, or given name only creates an LLM candidate; it never triggers an automatic merge. The structured LLM fallback sees at most five plausible candidates, may only return one of their IDs, and must exceed a confidence threshold. Otherwise the character remains separate.

## Data model

- `novels`: source metadata, `processing | ready | failed` status, progress, and a bounded error message.
- `chapters`: ordered raw text and structured summary. `(novel_id, chapter_number)` is unique.
- `characters`: canonical identity and first appearance. Canonical names are unique per novel.
- `character_aliases`: alternate names, unique per character.
- `events`: chapter-grounded facts with importance 1-5, evidence, and optional source offsets.
- `event_characters`: event-to-character many-to-many association.
- `relationships`: typed, chapter-grounded character edges with optional evidence.

All novel-owned records use database cascades. Events and relationships retain their chapter link, so every displayed fact can navigate back to source text. The application will verify that evidence offsets match the stored chapter before persisting them.

## Processing pipeline

```text
Upload -> create processing Novel -> store source file -> enqueue
  -> parse TXT/EPUB and detect chapters
  -> persist chapters and total count
  -> for each chapter, in its own transaction:
       structured extraction with timeout/retry
       Pydantic validation
       deterministic entity matching
       optional structured LLM resolution for ambiguous names
       persist summary, characters, aliases, events, relationships
       increment processed_chapters
  -> mark Novel ready
```

Parsing or unrecoverable chapter errors mark the novel failed and record a safe error message. A chapter transaction either commits all extracted data and progress together or rolls back. Logs contain identifiers and stage names, not API keys or complete book text.

## API design

All application endpoints use `/api`; health checks use `/health`.

| Resource | Endpoints |
| --- | --- |
| Books | `POST /api/books`, `GET /api/books`, `GET/DELETE /api/books/{id}`, `GET /api/books/{id}/status` |
| Chapters | `GET /api/books/{id}/chapters`, `GET /api/chapters/{id}` |
| Characters | `GET /api/books/{id}/characters`, `GET /api/characters/{id}`, `GET /api/characters/{id}/timeline` |
| Events | `GET /api/books/{id}/events`, `GET /api/events/{id}` |
| Relationships | `GET /api/books/{id}/relationships` |

Event listing accepts `character_id`, `importance`, and `chapter_id`. Relationship responses expose graph-ready nodes and edges while keeping PostgreSQL as the source of truth.

## Deployment boundary

The final Compose stack has three services: `frontend`, `backend`, and `postgres`. Configuration comes from environment variables. No credentials are committed. Alembic owns schema changes, and the backend uses SQLAlchemy 2.x async sessions with explicit transaction boundaries.
