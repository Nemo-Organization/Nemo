# History-Based Risk and Diverse Seed Implementation Plan

Status: accepted by the user and implemented on `feat/guardian-risk-history-seed`; final verification is recorded in the [release validation note](../../guardian/results/2026-12-02-risk-history-validation.md). Hosted deployment and judge credential issuance remain operator steps.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement task-by-task. Steps use checkbox syntax.

**Goal:** Make the history-based anomaly rule demonstrable through real transfers, diverse golden seeds and visible baseline values.

**Architecture:** Preserve server-owned risk evaluation, money locks and confirmation-time checks. Project existing persisted baseline facts into an additive API field; reuse existing actors and UI components. Seed changes apply only to fresh release-pinned batches.

**Tech Stack:** FastAPI, PostgreSQL, SQLAlchemy, Next.js, next-intl.

**Spec:** [Design and exact seed arithmetic](../specs/2026-12-02-risk-history-seed-design.md).

**User scope amendment:** remove manual reassessment from the frontend. Preserve baseline display, seeded profiles, READY acknowledgement and automatic confirmation-time checks. The updated UI UAT compares a canceled initial draft with a new draft after a real intermediary payment; API-level same-draft regression coverage remains valid.

## Global constraints

- Default policy remains all eligible settled outgoing transfers created in the past 30 days, at least five samples, amount >= max(2,000,000, 3 x median). No silent latest-three/latest-five change.
- Minimize exposed baseline facts; never transfer risk computation to the frontend.
- All seed transfers have genuine paired ledger entries and consistent account opening chronology.
- Preserve the existing six actors, three scenarios, ten bundles, main customer/cafe balances, traces and notice audiences.
- Preserve issued data. Fresh seed acceptance uses a new batch and recorded release SHA.
- Preserve existing styling tokens/components and paired VI/EN translations.

## Review focus

1. A transfer above 2 million can be normal for a sufficiently high baseline.
2. A real settled outgoing payment changes the next evaluation; cached ALLOW/WARN cannot bypass confirmation-time facts.
3. Pending, held, canceled, failed confirmations without settlement, incoming, foreign, too-old and future transactions cannot inflate the baseline.
4. Sparse history remains distinguishable from NORMAL, and recipient risk remains independent.
5. UI values match the persisted assessment, including fractional medians and old rows without baseline metadata.

### Task 1 — Verify and expose the actual baseline

**Files:** `Backend/app/risk/{facts,service}.py`, `Backend/app/api/schemas.py`, `Backend/app/transfers/{serialization,service}.py`, `Backend/app/main.py`, `docs/guardian/openapi.yaml`, `Backend/tests/test_{risk,assessments,transfers,contract,api_schemas,hold_reviews,reports}.py`.

**Produces:** Optional nullable `RiskAssessment.behavior_baseline` with exactly the seven fields in the design. Add a default-off `include_behavior_baseline` keyword to the shared assessment/transfer projection path. Enable it only after sender ownership is established in customer reads/actions, direct assess and the sender's 409 acknowledgement response. Ops and incoming responses keep it null. Keep existing fields and operation IDs. Version the additive API contract with the matching frontend update; no physical DB migration.

- [x] Add PostgreSQL HTTP regression cases for identical amounts under low/high histories, real history changes, stale acknowledgements, and future timestamp exclusion. Reproduce the future-row admission before changing collection, including a separate row with valid in-window creation but future completion.
- [x] Add upper-time bounds for the current creation-time window and reject future settlement timestamps from today's observations. Retain 30-day lower-bound, sender/account/sandbox scope and SUCCEEDED filter.
- [x] Project the seven baseline fields from the saved assessment facts. Missing legacy metadata yields null; never fill fabricated zero values. Add contract/projection tests for sender assess/read/confirm and 409 inclusion, Ops hold queue/detail/review and report-linked transfer exclusion, incoming exclusion, legacy null and even-count half-VND medians.
- [x] Verify `pytest tests/test_risk.py tests/test_assessments.py tests/test_transfers.py tests/test_contract.py tests/test_api_schemas.py` on disposable PostgreSQL and record the actual outcome.

### Task 2 — Make decisions verifiable in the existing UI

**Files:** `Frontend/src/lib/api/types/transfer.types.ts`, `Frontend/src/features/transfer/components/new-transfer/{risk-assessment-card,risk-action-footer,transfer-tab}.tsx`, paired `Frontend/src/i18n/messages/{vi,en}/transfer.json`, relevant feature types and a baseline-specific formatter if required.

**Consumes:** Task 1's optional baseline object. Never infer decisions from amount, fixed thresholds or local arrays.

- [x] Show sample count, history window, median and threshold using the API snapshot for both ALLOW and WARN. Fall back to existing risk presentation when baseline metadata is absent.
- [x] Explain “at least three times the median” as a multiplier. On insufficient history show the count and minimum five; keep recipient HOLD/WARN visible without labelling behavior normal.
- [x] Per the user scope amendment, omit the manual reassessment button on DRAFT/RISK_HELD/READY and remove its unused handler/session guard. Keep assessment on creation and automatic current-fact validation on confirmation; a fresh warning assessment requires a fresh acknowledgement.
- [x] Use baseline-only locale currency formatting with up to one fractional digit. Verify a median of 1,000,000.5 and threshold of 3,000,001.5 render accurately in VI/EN; 3,000,001 is NORMAL and 3,000,002 is ANOMALOUS. Do not change the global integer payment formatter.
- [x] Check VI/EN and responsive layout using existing cards/tokens. Verify no browser formula can disagree with the backend.
- [x] Run strict i18n, lint, typecheck and build. Browser-verify the two actors and dynamic cases from Task 3, including a stale open assessment.

### Task 3 — Diversify the golden seed without breaking the refund demo

**Files:** `Backend/app/demo/fixtures.py`, `Backend/tests/test_{fixtures,judge_provisioning,judge_suite,customer_queries,assessments}.py`, `docs/guardian/{scenarios,uat-guide,product-requirements,README,validation}.md`, `Backend/README.md`.

**Produces:** The design's exact five additional Binh payments, 17,360,000 opening, 45-day-safe opening chronology, unchanged 5,000,000 current balance and unchanged cafe 1,900,000. Seventeen total historical transfers; seven Binh baseline samples. No actor/credential/scenario expansion.

- [x] Write tests for the exact profile, opening/ledger reconciliation and timestamp ordering before changing fixtures. Exclude the 31-day payment; include the 4,500,000 outlier without replacing the median with the maximum.
- [x] Add the five history rows and opening adjustment. Preserve the original twelve transfers, orders, restrictions, traces and recipient histories of CAFE/NEW_RECIPIENT.
- [x] Add real HTTP acceptance: same 2,500,000 => Linh WARN/Binh ALLOW; Binh 2,999,999 => ALLOW and 3,000,000 => WARN; 3,200,000 changes WARN to ALLOW after a settled 1,500,000 intermediary.
- [x] On a separate fresh workspace, assess 3,200,000 after that intermediary, then settle 20,000. Confirming the previously ALLOW draft must return a fresh WARN/acknowledgement requirement, not execute from a cached assessment.
- [x] Verify sparse An and incoming-only cafe, and all existing refund/hold/notification journeys. Compare normalized data across all 30 newly seeded workspaces and verify retry never resets issued data.
- [x] Update UAT with actor, recipient, starting state, amount, expected sample count/median/threshold and pre/post balances for every case. Cancel and recreate the draft for the visible WARN-to-ALLOW comparison. Use two same-Binh tabs for the stale-ALLOW confirmation case. State which cases require a fresh smoke workspace and record the less-than-eighteen-day baseline freshness window.

### Task 4 — Integration and release gate

**Files:** Validation/audit record and release handoff; integration fixes only if needed.

- [x] Independently review algorithm/data/UI agreement; run the full backend suite and final frontend checks once source is stable.
- [x] Browser-run low/high/sparse profiles through the real API. Query stored assessment facts and ledger to corroborate the visible numbers; use no mocked risk responses.
- [x] Verify receiver money, normal refund, false-positive HOLD/READY, Ops trace/audience and cross-workspace isolation remain intact.
- [x] Prepare [bulk seed deployment notes](../../guardian/seed-deployment-notes.md) requiring a private release record of checkout SHA/image digest, fixture recipe, batch and creation/expiry times. The manifests themselves do not pin source. Actual hosted provisioning and credential issuance are deferred to the team's deploy operator; preserve old issued batches and use separate smoke workspaces.
- [x] Prepare the local review handoff with proof for each expected comparison and explicit policy/version changes. Keep the implementation committed on its feature branch for team review; do not push, merge, deploy or reset existing workspaces as part of this local task.
