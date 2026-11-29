# Guardian AI Runner & Citation Hardening (Design v2 — Approved)

**Date:** 2026-11-29  
**Branch:** `fix/guardian-ai-runner-hardening` (from `dev` @ `1383a87`)  
**Status:** Approved for immediate TDD implementation on `global.amazon.nova-2-lite-v1:0`

## Intent & Problem Statement

Live end-to-end verification against AWS Bedrock (`global.amazon.nova-2-lite-v1:0`) exposed two production reliability gaps masked by idealized mock tests:

1. **Ops AI `AI_BUDGET_EXCEEDED`:** Real models frequently execute Ops tools sequentially (1 tool per turn). Under a hardcoded 3-request cap with no enforced finalization phase, 3 sequential tool calls exhaust the budget before the model can emit its final JSON (`FAILED`, 91 output tokens).
2. **Customer AI spurious quote drops:** Minor Unicode normalization (NFC vs NFD), line-wrap whitespace, or self-corrected diacritics between `evidence.transcription` and `evidence.quotes[].text` dropped all quotes on 1/3 live runs, forcing a clear `PAY_FEE` vs `return_fee_vnd=0` scam into `UNCERTAIN`.
3. **Database cold-start margin:** `Backend/app/db.py` hardcodes `connect_timeout=5`, leaving narrow headroom when Neon PostgreSQL compute wakes from scale-to-zero.

## Approaches Considered

- **Approach A (Prompt-only within 3 requests):** Lowest diff, but leaves zero repair headroom for Ops and relies on model obedience rather than backend enforcement.
- **Approach B (Backend-enforced Finalization + Safe Citation Repair + Configurable Budgets & Models — Selected):** Enforces tool/finalization phases deterministically in `InvestigationRunner` and provider adapters, preserves valid pre-repair results on repair failure, keeps all OpenAPI v1.4 / DB / security contracts unchanged, and allows independent Customer/Ops model benchmarking later.
- **Approach C (Preload-heavy Ops without tool loop):** Eliminates budget failures but sacrifices the auditable read-only tool-guided investigation and `dossier.activity` receipts documented in `docs/guardian/ai-investigation.md`.

## Approved Design Decisions

### 1. Settings, Model Split & Database Timeout (`app/settings.py`, `app/db.py`, `app/main.py`, `app/investigation/provider.py`, `app/operations/router.py`)
- Add `db_connect_timeout: int = Field(default=10, ge=1, le=30)` and pass it in `create_database_engine` (`pool_pre_ping=True`, SSL untouched).
- Add `ai_ops_max_model_requests: int = Field(default=5, ge=1, le=10)` (Ops clamped at `min(5, settings.ai_ops_max_model_requests)` in `grouping.py`, keeping `max_tool_calls=4` and `20s` shared deadline). Customer keeps `ai_max_model_requests=3`.
- Add optional `ai_customer_model: str | None = None` and `ai_ops_model: str | None = None`, both falling back to `ai_model` when unset. No cross-model automatic fallback/rotation.
- Wire `app.state.ops_reasoning_model` when `ai_ops_model` is configured; `operations/router.py` uses `ops_reasoning_model or reasoning_model` so existing test overrides of `app.state.reasoning_model` remain intact.

### 2. Bounded Runner & Bedrock Finalization Enforcement (`app/investigation/runner.py`, `app/investigation/provider.py`, `app/investigation/tools.py`, `app/investigation/quotas.py`)
- Split execution cleanly into **Tool Phase** and **Finalization Phase** under one shared 20s deadline, one request budget (Customer: 3, Ops: 5), and one tool budget (4 individual tool executions). Never reset budgets across phases.
- Enforce `allow_tools = False` (`tool_schemas = []`) when:
  - entering the reserved final model request (`next_attempt >= context.max_model_requests`),
  - all tool executions are exhausted (`tool_calls >= context.max_tool_calls`),
  - in Customer runs once `get_customer_context` has already executed (`SUCCEEDED` or `NOT_FOUND`), or
  - executing a bounded schema or citation repair turn.
- **Adapter wire enforcement without mutating caller messages:**
  - `BedrockProxyModel` and `BedrockConverseModel`: when `tool_schemas` is empty and history contains `tool_use`/`tool_result`, serialize tool history into a new non-mutating message list using `assistant` / `user` plain text blocks wrapped in explicit `<tool_receipt>` trust-boundary delimiters (never promoted to `system` role, preserving server-issued `source_id` handles, canonical facts, and untrusted-data framing) and omit `toolConfig`. This satisfies Bedrock Converse validation while physically preventing further tool calls.
  - `OpenAICompatibleModel`: similarly flatten tool history and omit `tools` when `tool_schemas` is empty.
- **Runner defense-in-depth:** If a model still proposes `tool_calls` when `allow_tools` is `False`:
  - On the final turn or when `tool_calls >= max_tool_calls`: reject immediately without executing (`FAILED`, `AI_BUDGET_EXCEEDED`).
  - On an intermediate Customer turn after `get_customer_context` already ran: return a deterministic `DENIED` receipt without touching the DB.
- **Deadline propagation & quota visibility:**
  - Cap `tools.py` DB `statement_timeout` to `min(5000, max(1, int(remaining * 1000)))` and fail fast with `UNAVAILABLE` if `remaining <= 0` (matching `ops_tools.py`).
  - Cap `reserve_model_request` DB `statement_timeout` to remaining investigation budget and return remaining global quota / per-sandbox hourly usage metrics in internal `_execution` and `AI_MODEL_REQUEST_RESERVED` audit details (never exposed in public OpenAPI payloads).

### 3. Citation Normalization & Safe Bounded Repair (`app/investigation/citations.py`, `app/investigation/runner.py`)
- Apply `unicodedata.normalize("NFC", ...)` + controlled whitespace normalization ONLY to literal quote matching in both Customer and Ops (`_literal_quote_matches`). Never strip accents, fuzzy-match, alter stored source excerpts, or relax exact-reference (`CODE_PATTERN`), typed fact equality (`_scalar_equals_typed`), or authorization checks.
- Preserve `"Linked screenshot transcription is model-derived; inspect the original image."` inside `limitations[:8]` in `validate_ops_output`.
- **Safe single-shot citation repair:**
  - Evaluate each schema-valid candidate against a shallow clone of `InvestigationContext` (copied `source_catalog` and `citation_warnings`) before committing it.
  - Trigger at most 1 citation repair (only if `model_requests < max_model_requests` and `remaining > 3.0s`) ONLY when the model proposed at least one quote or `QuoteSupport` that failed literal verification (including decisive quotes for `PAY_FEE`, `INCOMING`, or `related_reports`). Never trigger solely because `finding == "UNCERTAIN"`.
  - Keep the validated pre-repair candidate intact: if repair times out, errors, fails schema validation, or degrades validated evidence/verdict, return the preserved valid pre-repair candidate rather than losing a valid verdict.

### 4. Prompts & Documentation (`app/investigation/prompts.py`, `docs/guardian/ai-investigation.md`, `Backend/README.md`, `Backend/.env.example`)
- Bump to `guardian-customer-v1.4` and `guardian-ops-v1.4`:
  - Customer: prohibit silently correcting OCR spelling inside quotes; require both a literal quote and `src_transfer.recipient_display_name` fact before emitting `PAYEE_DIFFERS_FROM_SENDER`.
  - Ops: instruct batching independent tools (`search_related_reports`, `lookup_reference` on `src_root_report`, optional `read_case`) in Turn 1, `get_batch_access_events` in Turn 2 if matched, then final JSON.
- Update docs and `.env.example` cleanly to document `AI_OPS_MAX_MODEL_REQUESTS=5`, `AI_CUSTOMER_MODEL`, `AI_OPS_MODEL`, `DB_CONNECT_TIMEOUT=10`, and the enforced finalization phase.

## Invariants & Non-Goals
- **Zero changes** to `docs/guardian/openapi.yaml` (v1.4.0, 35 operations, 55 schemas) or `docs/guardian/schema.sql` (19 tables, 161 columns).
- **Zero relaxation** of authorization, idempotency, money invariants, deterministic trace, or anti-hallucination guarantees.
- No automatic model fallback/rotation; no production deploy or merge to `dev`/`master` before review.
