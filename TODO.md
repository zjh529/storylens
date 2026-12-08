# StoryLens V1 Delivery Plan

Status legend: `[x]` implemented and verified, `[ ]` not yet implemented.

- [x] Phase 0 — Inspect repository, worktree status, and local toolchain.
- [x] Phase 1 — Document V1 scope, architecture, data model, pipeline, and API.
- [x] Phase 2 — Create the FastAPI/config/database/model/Alembic skeleton and health endpoint.
- [x] Phase 3 — Parse TXT and EPUB, detect chapters, expose fallback metadata, and test fixtures.
- [x] Phase 4 — Add strict extraction schemas and an OpenAI-compatible LLM service with timeout, retry, and validation.
- [x] Phase 5 — Resolve cross-chapter characters with normalization, aliases, conservative heuristics, and structured LLM fallback.
- [x] Phase 6 — Implement upload storage and the end-to-end background processing pipeline with progress and chapter transactions.
- [x] Phase 7 — Implement and test books, chapters, characters, timelines, events, and relationship APIs.
- [x] Phase 8 — Build the typed Next.js UI in demo-flow order: upload, processing, overview, chapters, characters, timelines, graph.
- [x] Phase 9 — Add the frontend/backend/PostgreSQL Docker Compose stack and verify a clean startup.
- [ ] Phase 10 — Complete README, loading/error/empty states, final QA, and demo assets; stop adding V1 features.

## Verification gates

- Backend: `pytest`, `ruff check`, `mypy`, application startup smoke test.
- Frontend: ESLint, TypeScript check, production build, focused component tests.
- Integration: upload a short TXT and EPUB, observe progress, inspect all V1 views, and trace an event to source evidence.
- Deployment: build and start a clean Compose stack, run migrations, and verify frontend/API/database connectivity.
