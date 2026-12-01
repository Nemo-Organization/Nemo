# Actor Transfers and Judge Suites Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver receiver-verifiable transfers and ten identical judge bundles covering all three scenarios.

**Architecture:** Reuse the current transaction ledger, CUSTOMER role, fixture engine and judge authentication. Add settled incoming receipt reads without broadening sender-owned command or AI access. Parallel workers own disjoint BE, FE and seed/provisioning files; integrate and independently review the combined result.

**Tech Stack:** FastAPI, SQLAlchemy/PostgreSQL, Next.js, React, next-intl, existing UI components.

**Spec:** `docs/superpowers/specs/2026-12-01-actor-transfers-judge-suite-design.md`

## Global Constraints

- Preserve existing UI styling tokens, components, feature structure and paired Vietnamese/English messages.
- All money writes remain server-owned, integer VND, transactional, account-locked and idempotent.
- Ten judge bundles each contain MAIN_REFUND, FALSE_POSITIVE and INSUFFICIENT_EVIDENCE: thirty isolated sandboxes.
- Credentials remain outside Git/logs; reapplying issued manifests never resets data.
- Reuse the current suitable checkout; no agent commits, pushes or deploys concurrently. Root integrates and verifies.
- Shared API and SHOP fixture decisions are exactly those in the spec.

## Review Focus

1. Incoming readers must not gain sender command, evidence, assessment or review privileges.
2. Incoming receipts must never imply held/READY money has arrived.
3. Direction must be part of frontend query keys; incoming rows have no outgoing actions.
4. Shop ownership must not break risk rules or alter existing seeded historical balances.
5. Provisioning must preserve existing five-actor manifests and issued state while new suites contain six actors.

### Task 1: Backend actor recipients and incoming receipts

**Files:** `Backend/app/demo/queries.py`, `Backend/app/demo/router.py`, `Backend/app/transfers/{router,service,serialization,ownership}.py`, `Backend/app/api/schemas.py`, affected BE tests excluding fixture/provisioning tests, `docs/guardian/openapi.yaml`.

**Interfaces:** Implements spec shared API. Consumes existing account ownership and forthcoming SHOP-owned CAFE fixture. Owns OpenAPI contract update to v1.6.0. Receiver list is settled receipts only; existing outgoing list stays default. Keep sender-only owned_transfer for all commands and evidence.

- [ ] Add failing PostgreSQL HTTP tests for customer-to-customer transfers, receipt identity/balances, private-field redaction, cross-sandbox/self denial and receiver command/AI-link denial.
- [ ] Run targeted tests, confirm expected feature failures, implement recipient scope and direction-aware list/projection.
- [ ] Extend schema/OpenAPI together; update precise old expectations for the new contract without weakening privacy tests.
- [ ] Verify transfers, drafts, risk, holds, authorization, contract and concurrency suites; report exact commands/results.

### Task 2: Frontend receiver history using existing style

**Files:** `Frontend/src/lib/api/types/transfer.types.ts`, existing transfer feature services/hooks/history/receipt components, session role labels if needed, VI/EN transfer messages and generated namespace outputs as required. No BE/docs writes.

**Interfaces:** Consumes direction filter and Transfer.sender/direction from spec. Outgoing calls default unchanged; message-check transfer picker remains outgoing. incoming rows display sender, + amount, completed time and full copyable/readable transfer ID, without confirmation/cancel/report actions. Reuse existing cafe display name.

- [ ] Read Frontend/AGENTS.md and installed Next.js documentation before edits.
- [ ] Add direction-safe DTO/query plumbing; use explicit direction in query cache keys.
- [ ] Add existing-style sent/received history control with VI/EN labels, masked counterparty, +/- amounts and refresh path for balances/history.
- [ ] Verify `npm run gen:i18n:strict`, `npm run lint`, `npm run typecheck`, `npm run build`; report actual results. Add behavior tests only if a meaningful harness already exists; root browser-checks the integrated flow.

### Task 3: Golden fixtures, ten three-scenario judge suites and UAT

**Files:** `Backend/app/demo/fixtures.py`, `Backend/app/provision_judges.py`, new `Backend/app/provision_judge_suite.py` if useful, `Backend/tests/test_{fixtures,judge_provisioning,sessions,judge_auth}.py` where fixture expectations require it, new suite tests, `Backend/README.md`, `docs/guardian/{uat-guide,scenarios,product-requirements,data-model,architecture,README,CHANGELOG,validation}.md` as relevant. Do not edit shared OpenAPI/schema or transfer implementation.

**Interfaces:** SHOP actor owns CAFE; original ledger-derived balance 1,900,000 VND preserved. New manifests include six actors; legacy five-actor manifests still validate/reapply. Suite maps ten index-matched workspaces across three scenario batches; explicit expires-at, protected output path, no credential logging. No actual external provisioning/deploy by worker.

- [ ] Add failing tests for shop actor/account ownership, same-seed normalized business data across workspaces, suite count/scenario mapping, idempotency and legacy compatibility.
- [ ] Implement minimal fixture/provisioning changes. Preserve all original scenario risk/order/report/trace facts and starting customer balances.
- [ ] Supply CLI and private handout generation for ten bundles/three scenarios; output safe counts only.
- [ ] Update UAT with precise sender/receiver checkpoints (Linh 10,000,000 -> 9,980,000; cafe 1,900,000 -> 1,920,000), actor transfer, hold/READY no credit, isolation, expiry and fresh-run instructions.
- [ ] Run fixture/provisioning/auth/session tests and report commands/results.

### Task 4: Integration, independent review and release readiness (root)

**Files:** Integration fixes, validation record, final release notes only after workers finish.

- [ ] Create a dedicated disposable PostgreSQL container/database for this task; never reset the app database. Share isolated test DBs or serialize schema-resetting suites.
- [ ] Review task diffs, settle interface mismatches, run backend full suite plus FE checks once on final integrated code.
- [ ] Browser-verify normal actor/shop receipt, same ID, refresh persistence and incoming controls using isolated sessions; verify EN/VI.
- [ ] Dispatch independent review with full diff/spec/test evidence; resolve material findings and reverify affected behavior.
- [ ] Inspect deployment mechanism, current environment and release credentials. Deploy only through the authorized available route; if credentials/target are missing, finish a concrete release-ready handoff and report the exact missing dependency.
- [ ] Record actual verification, remaining hosted gates and private provisioning artifact locations without exposing passwords.
