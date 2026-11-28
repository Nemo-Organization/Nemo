# Guardian AI Runner & Citation Hardening Implementation Plan

**Spec:** `docs/superpowers/specs/2026-11-29-ai-runner-hardening-design.md`  
**Branch:** `fix/guardian-ai-runner-hardening`

## Task Groups (Strict TDD)

### Group 1: Settings, DB Connect Timeout, Separate Customer/Ops Model Wiring
1. **RED:** Write tests in `Backend/tests/test_ai_hardening.py` covering:
   - `Settings(_env_file=None)` defaults: `db_connect_timeout=10`, `ai_ops_max_model_requests=5`, `ai_customer_model=None`, `ai_ops_model=None`.
   - `build_reasoning_model` using `ai_customer_model` / `ai_ops_model` with fallback to `ai_model`.
   - `create_app` routing Customer analyses to customer model and Ops investigations to `ops_reasoning_model` when configured, while still honoring `app.state.reasoning_model` override in tests.
   - `create_database_engine` forwarding `connect_timeout=settings.db_connect_timeout`.
2. **GREEN:** Update `Backend/app/settings.py`, `Backend/app/db.py`, `Backend/app/investigation/provider.py`, `Backend/app/main.py`, `Backend/app/operations/router.py`, `Backend/app/investigation/grouping.py`, `Backend/tests/ai_support.py`.

### Group 2: Provider Adapter No-Tool Finalization & Trust-Boundary Preservation
1. **RED:** Add unit tests in `Backend/tests/test_ai_hardening.py` covering:
   - `BedrockProxyModel`, `BedrockConverseModel`, and `OpenAICompatibleModel` with `tool_schemas=[]` after prior `tool_use` / `tool_result` history: omits `toolConfig`/`tools`, flattens tool history into `<tool_receipt>` user text blocks (never `system`), preserves `source_id` / facts / untrusted framing, and does NOT mutate caller `messages`.
   - Prompt injection embedded inside a `tool_result` stays inside `role="user"` `<tool_receipt>` tags, never promoted to `system`.
2. **GREEN:** Implement non-mutating tool-history flattening in `Backend/app/investigation/provider.py`.

### Group 3: Citation Normalization (NFC + Whitespace), Safe Pre-Repair Preservation & Runner Enforcement
1. **RED:** Add PostgreSQL integration tests in `Backend/tests/test_ai_hardening.py` covering:
   - Unicode NFD vs NFC Vietnamese quotes matched in both Customer and Ops without altering stored source excerpts; exact-reference and typed-fact checks remain strict.
   - Ops 4 sequential tool calls (1 tool/turn) + Turn 5 forced finalization (`tool_names == []`) -> `SUCCEEDED` with valid findings/related reports.
   - Final-turn enforcement when a model ignores `tool_names == []` -> `FAILED`, `AI_BUDGET_EXCEEDED`, zero 5th tool execution.
   - Customer `get_customer_context` succeeded on Turn 1 -> Turn 2 receives `tool_names == []`; repeated call before final turn denied without DB query.
   - Citation repair triggered on dropped decisive quote -> Turn 3 repairs and yields `MISMATCH` within 3-request budget.
   - Pre-repair preservation: Turn 2 yields valid `MISMATCH` with 1 dropped secondary signal quote -> Turn 3 repair times out or returns invalid JSON -> Turn 2 valid `MISMATCH` is preserved (`SUCCEEDED`), never lost.
   - Legitimate `UNCERTAIN` (ambiguous message / unknown fee / unreadable image, 0 dropped quotes) -> NO repair triggered, `UNCERTAIN` preserved.
   - Deadline propagation (`tools.py` & `quotas.py`) and concurrent quota metrics recorded in `_execution` / audit without changing OpenAPI responses.
   - Ops `limitations[:8]` preserves screenshot transcription model-derived caveat even with 6+ model limitations.
2. **GREEN:** Update `Backend/app/investigation/citations.py`, `Backend/app/investigation/runner.py`, `Backend/app/investigation/service.py`, `Backend/app/investigation/grouping.py`, `Backend/app/investigation/tools.py`, `Backend/app/investigation/quotas.py`.

### Group 4: Prompts & Documentation Sync
1. Update `Backend/app/investigation/prompts.py` (`guardian-customer-v1.4`, `guardian-ops-v1.4`).
2. Sync `docs/guardian/ai-investigation.md`, `Backend/README.md`, `Backend/.env.example`.

### Group 5: Verification & Live Neon E2E
1. Run `ruff check .`, `ruff format --check .`, and full PostgreSQL 18 regression suite (`294+` existing + all new hardening tests, 0 failures, 0 skipped).
2. Run **full live E2E** directly against **real Neon PostgreSQL + real Neon S3 + real Hardened AWS Lambda (`global.amazon.nova-2-lite-v1:0`)**:
   - Full primary journey (Customer AI + S3 + Ops AI + Trace + Notices + Refund + Restrictions + Audit + Money invariants).
   - Repeated live checks (Demo Customer, Legit Purchase, Prompt Injection, Ops Investigation) + clean up test sandboxes and S3 objects.
3. Report file list, design-to-implementation mapping, mock/local vs live Neon results, latency/tokens/cost, and git diff/commit summary for independent review.
