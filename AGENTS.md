# Nemo implementation context

Guardian's agreed delivery pack starts at `docs/guardian/README.md`; the shareable overview is `docs/guardian/team-brief.md`. Read product requirements, `ai-investigation.md`, architecture, data model and OpenAPI before implementing a task. The product-wide plan is `docs/superpowers/plans/2026-11-23-guardian.md`; backend execution detail is `docs/superpowers/plans/2026-11-24-guardian-backend-api.md`. Task prompts are in `docs/guardian/agent-prompts.md`.

- Keep `Frontend/` and `Backend/` casing and the existing frontend feature structure. `Frontend/AGENTS.md` contains additional Next.js instructions.
- Frontend work reuses current styling tokens, components and i18n namespaces. Use paired English/Vietnamese locale keys and strict namespace generation.
- Backend is a proposed Python FastAPI modular monolith using PostgreSQL. SQLAlchemy models and versioned Alembic migrations must agree with `docs/guardian/schema.sql`.
- Treat OpenAPI field names/enums and documented state transitions as shared agreements. Update related docs and callers together when an implementation requires a change.
- Resolve actor permissions and sandbox ownership on the server. AI proposes evidence. Server code enforces restrictions, reservations and money writes.
- AI tools are bounded, read-only and role-scoped. Validate private quote/fact supports before projecting a public dossier; do not expose raw execution metadata or model reasoning. Contract v1.1 preserves existing endpoints and adds optional dossier responses, not chat/streaming. Contract v1.2 adds optional additional_actions and finding signals. Files in `docs/guardian/archive/` are historical versions; do not implement from them. Contract v1.3 adds optional claimed_transfer_direction.
- Use PostgreSQL for meaningful concurrency tests. Run the checks for the assigned task and report actual results.
- The `leads`, `endpoints` and `logs` frontend examples are scaffold features. Their mock business concepts do not define Guardian.
- Follow the repository's existing branch policy. A local implementation task does not authorize pushing, merging or deploying externally without the user's instruction.

## Quick Setup, Verification & Documentation Map

- Full end-to-end architecture, financial safety rules, bounded AI design, quantitative evaluation results, UAT matrix (`J-00..J-12`), and A–Z local/Docker setup instructions live in `README.md` (Section 6: *How to Run & Verify*).
- **Local run (`demo` mode, PostgreSQL only — no external AI/S3 keys required):**
  1. Start PostgreSQL 16 (`docker run ... postgres:16-alpine` on `127.0.0.1:5433`, see `README.md`).
  2. Backend (`http://localhost:8080`): copy `Backend/.env.example` → `Backend/.env` (`GUARDIAN_AUTH_MODE=demo`, `PUBLIC_APP_ORIGIN=http://localhost:3000`, `DATABASE_URL=...`), run `cd Backend && uv sync --locked && uv run alembic upgrade head`, then launch via `run.bat` / `.\run.ps1` / `bash run.sh` (or `Backend/Dockerfile` for built-in Vietnamese Tesseract OCR).
  3. Frontend (`http://localhost:3000`): `cd Frontend && npm install && cp .env.example .env.local && npm run dev`.
- **Verification commands:**
  - Backend: `cd Backend && uv run ruff check . && uv run ruff format --check . && uv run pytest -q && uv run alembic heads` (set `TEST_DATABASE_URL` to a dedicated PostgreSQL test database for the full 371-test integration suite).
  - Deploy/Seed orchestration: `cd Backend && uv run python -m unittest discover -s ../deploy/gcp/tests -v` (31 tests).
  - Frontend: `cd Frontend && npm run gen:i18n:strict && npm run typecheck && npm run lint && node scripts/test-assessment-state.mjs && npm run build`.
- **Key specifications & evidence:** `docs/guardian/architecture.md`, `docs/guardian/ai-investigation.md`, `docs/guardian/database-specification.md`, `docs/guardian/schema.sql` (21 domain tables), `docs/guardian/openapi.yaml` (v1.7.0, 34 paths / 39 ops), `docs/guardian/uat-guide.md`, `docs/guardian/evaluation.md`, and `docs/guardian/results/`.
