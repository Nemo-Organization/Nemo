# Guardian specification changes

## 2 December 2026 — API contract 1.7, visible history baseline and diverse seeds

- Added optional nullable `RiskAssessment.behavior_baseline` with seven persisted policy/history values. Only sender-owned customer responses expose it; Ops and incoming views retain their existing privacy boundaries. No database migration or new endpoint is required.
- Preserved `guardian-rules-v1`: at least five settled outgoing observations created within 30 days, with amount >= max(2,000,000 VND, three times the median). Excluded future-created and future-completed history from today's baseline.
- Added baseline details for ALLOW/WARN and explicit insufficient-history text using existing styling and VI/EN translations. READY warnings can be acknowledged; the assessment API honors the exact approved restriction. Per user request, the manual reassessment button and its frontend handler were removed; confirmation still checks current facts automatically.
- Expanded each fresh scenario to seventeen historical transfers. Binh now has seven eligible samples, a 1,000,000 VND median and a 3,000,000 VND threshold, while retaining his 5,000,000 VND balance. Existing issued workspaces are preserved.
- Added real-payment, stale-assessment, half-VND, privacy, concurrency and thirty-workspace seed checks. See [validation](results/2026-12-02-risk-history-validation.md), [UAT J-12](uat-guide.md#j-12--hồ-sơ-rủi-ro-theo-lịch-sử-workspace-thử-nghiệm-mới) and [bulk seed deployment notes](seed-deployment-notes.md).

## 1 December 2026 — API contract 1.6, transfer receipts and judge suites

- Added `direction=INCOMING` to `GET /transfers` for settled receipts into the caller's accounts. Receipts include the existing transfer ID and masked sender identity. Detail, commands, linked reports and AI access remain sender-owned.
- Added other customers' accounts to the same-sandbox recipient picker. Corner Cafe logs in as a CUSTOMER and owns the seeded cafe account with VND 1,900,000 in existing historical credits.
- Added `app.provision_judge_suite` for ten judge bundles, 30 isolated workspaces and individual private handouts. Reapply preserves issued data. Legacy five-actor manifests remain valid.
- Preserved the previous [OpenAPI v1.5.0 contract](archive/openapi-1.5.0.yaml) byte-for-byte in the archive.

## 30 November 2026 — API contract 1.5, judge authentication

Scope: additive judge-mode access on top of the existing demo flow. No deployment, private credential delivery or live provider changes are included.

- Added `GET /auth/mode`, `POST /auth/login` and `POST /auth/logout`. Login uses pre-issued, salted scrypt credentials, an HttpOnly actor cookie, database-backed attempt limits and generic invalid-credential errors. Logout revokes the presented server session.
- Added `POST /ops/refunds/{id}/settle`, restricted to the same-sandbox OPERATOR in judge mode and guarded by the existing account/refund locks, ledger constraints and audit trail.
- Demo creation, actor switching and controller-based refund settlement are disabled by the server in judge mode, including requests carrying valid legacy demo-controller cookies. Demo mode remains the default and retains all three scenario options.
- Added judge-account/sandbox bindings and bounded login-rate state in additive migration `0002_judge_auth`. Existing sessions migrate with no judge binding and remain demo-only. The schema now has 21 tables and 174 columns.
- Added `app.provision_judges` to generate private credential manifests and atomically seed isolated workspaces using `seed_sandbox`. A repeated manifest verifies credentials and leaves issued fixture data unchanged.
- Updated the sign-in card with localized username/password form in judge mode, preserving the demo scenario picker, current components and page layout. `/me` remains the source of truth on reload/focus, and judge logout performs server revocation.
- The UI UX Pro Max skill was requested but unavailable in the loaded skill catalog and workspace. The current sign-in screen and shared components remain the visual reference.
- Archived the previous OpenAPI v1.4.0 contract byte-for-byte in [archive/openapi-1.4.0.yaml](archive/openapi-1.4.0.yaml). This revision introduced the v1.5.0 contract.

## 28 November 2026 — API contract 1.4, Frontend integration alignment

Scope: additive API contract update aligned with `docs/guardian/frontend-api-gaps.md`, without modifying the original 19-table / 161-column PostgreSQL schema or relaxing any authorization, money, or AI safety invariant. This historical contract is preserved as [OpenAPI v1.4.0](archive/openapi-1.4.0.yaml).

- Added three additive operations (35 operations across 30 paths):
  - `GET /api/v1/ops/holds/{id}` (`getOpsHold`, returns `OpsHoldDetail`) so operators can load hold detail, sender identity, linked analysis and recipient restriction history directly.
  - `GET /api/v1/analyses` (`listAnalyses`, returns `AnalysisList`) so customers can restore analysis history across page reloads without re-invoking the AI provider.
  - `POST /api/v1/notifications/{id}/read` (`markNoticeRead`, returns `Notice`) backed by the existing `notifications.read_at` column.
- Added optional `?recipient_account_id={uuid}` query filter to `GET /api/v1/ops/recipient-restrictions`.
- Added optional additive response projections backed by existing database tables/columns:
  - `Transfer`: `customer_name`, `held_at`, `reviewed_by_name`.
  - `OfficialFacts`: `order_reference`, `order_amount_vnd`.
  - `Analysis`: `created_at`.
  - `Report`: `recipient`, `reporter`.
  - `RelatedReport`: `summary`, `status`.
  - `Investigation`: `ran_at` (raw `model_calls`/`tool_calls` execution metadata remains excluded per `ai-investigation.md`).
  - `AccessEvent`: `partner_name`, `before_report`.
  - `ReportDetail`: `reporter`, `recipient`, `linked_transfer`, `linked_order_reference`, `active_restriction`, `restriction_history`, `latest_investigation`.
  - `Restriction`: `created_by_name`, `revoked_at`, `revoked_by`, `revoked_by_name`.
  - `NoticePreview`: `batch_label`, `suggested_title`, `suggested_body`, `already_published`, `recipient_orders` (`NoticeRecipientOrder`).
- Archived OpenAPI 1.3.0 byte-for-byte in [archive/openapi-1.3.0.yaml](archive/openapi-1.3.0.yaml); it was superseded by v1.4.0.

## 26 November 2026 — API contract 1.3, claimed transfer direction

Scope: documentation and executable API specification only.

- Added optional `ModelEvidence.claimed_transfer_direction` (INCOMING, OUTGOING, UNKNOWN). Operations, paths, request bodies and required fields are unchanged.
- Resolved the rule 1 open item from 1.2: finding rule 1 reads this field with a validated quote and compares it with the linked transfer's direction. Added it to held-out labels, metrics and required checks.
- Archived OpenAPI 1.2.0 and the 1.2.0 fixtures byte-for-byte. Added dated "Contract 1.3 amendment" sections; the 1.2 text stays in place.

## 25 November 2026 — API contract 1.2, evaluation labels and baseline

Scope: documentation and executable API specification only. No runtime code, migration or deployment changes.

- Added optional `ModelEvidence.additional_actions` and a nullable `InvestigationFinding.signal`, plus the `InvestigationSignal` schema. Operations, paths, request bodies and required fields are unchanged.
- Defined the seven requested_action codes, their precedence for multi-request messages, ordered finding rules (two MISMATCH, one CONSISTENT, UNCERTAIN otherwise) and a fixed UI safety message for secret/login requests.
- Defined six message signals plus OTHER, their support requirements and neutral display. Added `recipient_display_name` to the TRANSFER fact allowlist.
- Specified the keyword baseline: input text, normalization, four term groups, decision order, reference pattern and freeze rule.
- Recorded the NEW_RECIPIENT live-guide variant, held-out case handling outside the repository, the plain-Python runner decision and the open rule 1 direction field.
- Added the new rules as dated "Contract 1.2 amendment" sections in evaluation.md and ai-investigation.md. The 1.1 text stays in place with pointers to the amendment.
- Archived OpenAPI 1.0.0 and 1.1.0 and the 1.1.0 fixtures byte-for-byte in [archive](archive/README.md).
- Updated the two fixtures and added notes to FE integration, team brief, architecture, API examples, the BA prompt, AGENTS.md and the backend README.

## 25 November 2026 — API contract 1.1, bounded AI investigation

Scope: documentation and executable API specification only. No business API, model adapter, migration, billing change or cloud deployment is implemented by this revision.

- Added a [team brief](team-brief.md) and [bounded AI design](ai-investigation.md).
- Retained 32 operations on 28 paths, existing request bodies/auth/status responses and all previous response fields. Added optional nullable dossier to Analysis and Investigation, plus four shared dossier schemas.
- Defined separate customer/Ops read-only tool registries, initial root context, private per-claim support validation and server-generated activity. Tools cannot mutate money/policy/notices.
- Defined a shared 20-second, three-model-request, four-tool budget, logical-vs-provider quotas, pre-admission vs accepted-run failures and canonical replay.
- Preserved exact reference/batch/access tracing, forwarding uncertainty, independent trace availability and human-reviewed actions. Clarified preview before report resolution versus publication after resolution.
- Retained 19 tables/161 physical columns, key/type definitions and executable SQL unchanged. Documented versioned ai_runs JSON projection and private execution receipts.
- Updated customer/Ops UI guidance, FE adapters, safe error/PENDING recovery and complete synthetic JSON fixtures. No general chat or streaming added.
- Aligned architecture/deployment to private Neon S3 evidence storage alongside Neon PostgreSQL and Cloud Run; provider choice remains configurable and unverified until a live smoke.
- Updated both plans, prompts, scenarios, evaluation and setup guidance. Added no training/fine-tuning, real-money settlement or automatic provider rotation to core.

Validation: see [the validation record](validation.md). Schema/example/syntax checks do not validate runtime behavior, model quality, provider quota or live deployment.
