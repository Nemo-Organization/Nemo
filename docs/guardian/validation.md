# Specification validation record

## 2 December 2026 — v1.7 history-based risk and diverse seed

See the [implementation validation record](results/2026-12-02-risk-history-validation.md) for this feature branch's PostgreSQL, frontend, browser and release handoff evidence. This local change preserves the 30-day median policy and issued workspaces; [bulk seed deployment](seed-deployment-notes.md) remains an operator step after review.

## 1 December 2026 — v1.6 actor transfers and judge suites

### PostgreSQL and backend checks

The integrated actor-transfer candidate passed **352 tests, 0 failures, 0 skips**, in 275.18 seconds on a task-created PostgreSQL 16 container. The tests use a dedicated `TEST_DATABASE_URL`, not the development Neon database. Coverage includes receiver balances and matching transfer IDs, customer-to-customer settlement, opposite-direction concurrency, sender-only commands/evidence, incoming-field redaction, HOLD/READY, fixtures, legacy manifest compatibility, thirty-workspace suite integrity and no-reset reapplication. Ruff lint, format, dependency lock, OpenAPI 1.6 validation and Git whitespace checks passed.

The first aggregate run found an order-dependent maintenance test: a pending image-analysis cleanup anchor left by an earlier failure test also became stale during the longer suite. Production maintenance correctly processed both sandboxes. The regression now accounts for all eligible rows, verifies exact per-run and per-sandbox audit outcomes and rolls back its global reconciliation. The corrected aggregate run is the 352-pass result above.

### Frontend checks

Strict VI/EN namespace generation, ESLint, TypeScript and the production Next.js build passed. The final receipt UI shows signed posted money, unsigned unsettled/canceled requests, masked counterparties and full copyable IDs. Direction is stored as a non-sensitive URL enum; sender-owned evidence pickers remain outgoing-only. Three executable React/source regression checks passed for signed amounts and direction remount behavior.

The browser drove Linh's 20,000 VND payment through the production Next proxy. Linh changed from 10,000,000 to 9,980,000 and Corner Cafe from 1,900,000 to 1,920,000. Both histories showed the same full transfer ID; reload preserved the balance and incoming selection. A canceled cafe-to-An draft stayed unsigned at 20,000 VND and left the cafe's balance unchanged. VI/EN receipt copy, 638/660px header layout and an actual local API outage/recovery were checked. During refetch failure the UI retained Received and the last known balance with an explicit retry alert.

### Live provider and object-storage UAT

The [live HTTP UAT report](results/2026-12-01-live-uat.md) records the actual Next proxy, FastAPI, local PostgreSQL, Bedrock-proxy Nova and development S3 object store. Five logical AI runs made twelve persisted provider requests; all completed without timeout. Money/hold/reconfirmation, byte-identical image retrieval and access denial, exact trace, notice audience and retry checks passed. These are live provider/storage results, not injected adapters.

The pre-fix live run found a narrative defect in three of four customer dossiers: free-form text described an APPROVED refund as already paid. Structured status, fee facts, money and verdict enums remained correct. A separate browser run reproduced the narrative defect while successfully completing real analysis and evidence-linked report submission. This issue is tracked in the report for a focused fix and distinct live retest; a correct verdict enum alone is not a pass for narrative fidelity.

### Provisioning, GCP and release boundary

Generated a private release suite with ten handouts, thirty scenario workspaces and 180 credentials, with an explicit expiry of 15 December 2026 at 23:59:59 Asia/Bangkok. The files are outside Git in an operator-only local directory. All handouts match the manifests, and a source scan found none of their passwords in tracked or unignored files. Generating local manifests does not create hosted accounts.

The user will deploy. The [GCP plan](cloud-deployment.md) targets Cloud Run and Cloud SQL PostgreSQL, with Neon used only for development. Actual Cloud SQL provisioning, database-role grants, private Cloud Storage compatibility, HTTPS/Secure cookies, hosted provider/storage checks and final distribution remain operator acceptance gates. See the [deployment handoff](release-1.6.md). No GCP resources or hosted judge database were created by this local validation.

## 30 November 2026 — Guardian v1.5 local validation

Verified the working-tree candidate with synthetic accounts and disposable PostgreSQL. The original local process at port 8080 served v1.4 and returned 404 for `/api/v1/auth/mode`. The browser run used the v1.5 FastAPI app and the production Next.js build on separate local ports, with browser requests going through the same-origin Next proxy.

| Check | Observed result |
| --- | --- |
| Backend regressions | 335 passed on PostgreSQL 18.6. Coverage includes authorization and CSRF, rate limits, refunds and ledger, HOLD/READY, AI failure handling, trace, notice recipients, and OpenAPI parity (39 operations across 34 paths). |
| Migration | `0001_guardian` → `0002_judge_auth` kept a pre-existing actor session and matched the SQL and ORM schema. The container also upgraded a fresh PostgreSQL 16.14 database. Offline SQL creates 22 tables including Alembic's own table. |
| Frontend build | Strict EN/VI message generation, ESLint and the production build with TypeScript passed. |
| Judge browser | Chrome exercised EN/VI sign-in, invalid credentials, session reload and logout, notice preview language switching and publishing. Requests through the browser proxy covered financial state, analysis and report handoff, trace, An/Mai audience, and refund authorization. Reusing the signed-out session returned 401. |
| Demo browser | The actor picker appeared in demo mode. Switching Linh → Ops within `MAIN_REFUND` kept the workspace. Each of `FALSE_POSITIVE` and `INSUFFICIENT_EVIDENCE` opened a separate workspace. |
| Provisioning | Created three independent judge workspaces plus one for each alternate scenario in the temporary database. Backend tests cover retrying the same manifest and refusing a conflicting batch. |
| Linux backend image | Built the production image, confirmed UID 10001 and `vie` data, and tested OCR over stdin. The sample extracts `Mã hồ sơ` and `A-017` by default. Setting `AI_OCR_ENABLED=false` returns `DISABLED`. |
| Static checks | Ruff lint/format, backend dependency lock and Git diff whitespace passed. |

The analysis smoke used a scripted provider and in-memory evidence storage. Remaining release acceptance covers the hosted HTTPS proxy and Secure cookie round-trip, the live model and object store, and the full [judge walkthrough](uat-guide.md) on the deployed build. Ops refund settlement is covered at the API layer. The local run used no provider quota and performed no deployment or shared-database writes.

### UI walkthrough on the revised build

Chrome drove the production Next.js build through the v1.5 API and a disposable PostgreSQL database. The walkthrough used separate Customer and Ops accounts, submitted a normal transfer, approved a held transfer and reconfirmed it as the customer, then rejected a second hold and verified that the reserve was released. The Ops screen showed the completed state after reconfirmation. Switching to the customer history tab refreshed the wallet and displayed zero on hold without reloading the page.

An and Linh submitted separate reports from the web with A-018 and A-017. Both traced to the same batch. Customer analysis sent the EN header and Ops investigation sent the VI header. Ops resolved the report, previewed and published the notice. An received it and Mai did not. This run used a scripted provider.

Sign-in, Transfer, the Ops queue, hold detail, report detail, notice preview and Refunds were checked at 1440, 390 and 320 pixels. The checked pages fit without page-level horizontal overflow. The Ops language switch worked at 390 pixels, the report/hold IDs opened details from the mobile queue, and sign-out returned the browser to sign-in. Strict i18n, ESLint, the build and 35 targeted backend tests passed. The many-batch notice selector remains tracked in the [trace seed plan](../superpowers/plans/2026-11-30-guardian-trace-seed.md).

## 29 November 2026 backend acceptance

Backend Tasks 10–15 extend the `e091131` baseline on `feat/guardian-task9-ai`. The implementation exposes all 35 OpenAPI v1.4.0 operations across 30 paths. Whole-contract tests validate both OpenAPI 3.1 documents, resolve response schemas and compare all 55 component shapes, required/null fields, enums, security, tags, request references and success/error status coverage. Schema/model DDL remains 19 tables / 161 columns; there is no new migration.

Acceptance covers every protected operation's missing identity, wrong role where applicable, mutation Origin/CSRF, and foreign resource IDs; list operations return only the permitted scope. Shared owner/operator reads and demo-controller credentials retain their documented permission rules.

The primary HTTP journey asserts posted balances 10,000,000 → 9,980,000 → 10,480,000, one 20,000 reservation and its release, live-shaped injected AI evidence, canceled-transfer reporting, exact A-017 trace, validated Ops investigation and notices for Linh/An/Binh with Mai excluded. Identical publication and refund retries leave counts/balances unchanged. Separate failed and timed-out AI journeys preserve cancellation/refund; two full concurrent sandboxes remain isolated. False-positive acceptance proves revocation, READY without debit, replacement-HOLD invalidation without new reservation/deadline extension, and one customer-reconfirmed debit.

Maintenance acceptance proves overlapping expiry, conditional stale-run timeout, late-finalizer protection, 24-hour grace, object deletion before cascade, durable retry anchors on storage failure, upload-process-death recovery, redacted failure exit status and the real module entrypoint. All runtime DB tests use disposable PostgreSQL 18 on loopback port 55441; tests do not load database URLs from `Backend/.env`.

| Check | Observed result |
| --- | --- |
| Delivery commits (`feat/guardian-task9-ai`) | `4b40140` (Task 10), `e87db6c` (Task 11), `1c3fd45` (Task 12), `ec046a4` (Task 13), `9a3d720` (Task 14), `6582bb8` (branch review fixes), plus Task 15 acceptance commit on top of `e091131` |
| Full PostgreSQL 18 pytest suite | **294 passed, 0 failed, 0 skipped** (`114.67s`, disposable loopback PostgreSQL 18) |
| Concurrency / race repeat check (`test_money_concurrency.py`, `test_ai_quotas.py`, `test_maintenance.py`) | **23 passed** × 2 consecutive runs (`8.33s`, `8.17s`) |
| Ruff lint & formatting | `uv run ruff check .` 0 errors; `uv run ruff format --check .` 109 files formatted |
| Dependency lock & migrations | `uv lock --check` resolved 63 packages; `uv run alembic heads` = `0001_guardian (head)`; downgrade/upgrade ×2/offline SQL = 20 `CREATE TABLE` |
| Independent Superpowers code review | Two independent read-only reviewers (A: Tasks 10/11/13 + router/schemas/audit; B: Tasks 12/14/15 + Ops AI/maintenance/acceptance): 0 Critical, all 7 Important + selected Minor findings fixed and re-verified (`Ready to merge: Yes` from both) |

Automated AI/storage acceptance uses injected adapters (`InMemoryEvidenceStore`, `ScriptedModel`) against real PostgreSQL; live storage round-trip and live Bedrock proxy verification were recorded separately in Task 9 (`e091131`), and deployed frontend/hosted Cloud Run verification remains a separate release gate. Nothing was pushed, merged, deployed, or migrated on Neon by this pass.

Validated locally on 23 November 2026 against the inspected Nemo dev checkout. This record covers the delivery documents and executable schema/contract. Application acceptance tests are assigned in the implementation plan and require the application to be built.

| Check | Result |
| --- | --- |
| OpenAPI 3.1 validation | Passed with openapi-spec-validator 0.9.0 |
| Unique operation IDs | 32 operations across 28 paths, all unique |
| JSON schema references | Resolved during OpenAPI validation |
| Concrete API examples | Seven JSON examples validated against their contract schemas |
| PostgreSQL DDL | Applied successfully to a fresh isolated PostgreSQL 18.6 database; 19 tables created |
| Constraint checks | Eight negative insertion/update checks passed |
| Nullable merchant fee | Missing fee accepted; fee 0 without provenance rejected |
| SQL/API transfer, report and refund states | Checked for enum consistency |
| Markdown links | All relative links resolve |
| Whitespace | No trailing whitespace in delivery files |
| Field-level DB specification | All 19 table sections and 161 column rows match SQL names, order, types, nullability and defaults |
| Per-field key annotations | Dedicated Key type and Key definition / reference columns identify PK, UQ and FK directly, including composite groups and partial unique indexes; checked against DDL |
| Cloud runbook examples | All five Bash command blocks pass shell syntax validation; cloud commands were not executed |
| Cloud design consistency | Architecture, delivery tasks and agent prompts now specify a public Next frontend and IAM-authenticated private FastAPI backend |

The eight negative checks exercised cross-sandbox transfer FKs, account over-reservation, verified fee provenance, duplicate draft request keys, hold-without-reservation, terminal-transfer timestamps, duplicate active recipient restrictions and duplicate debit entries. Test changes were rolled back. The isolated temporary PostgreSQL instance was stopped after validation.

The proposed database compatibility floor is PostgreSQL 16. The available local binary was PostgreSQL 18.6, so run the migration again on the selected production database version in Task 2. The DDL uses features available in PostgreSQL 16, but that target-version run is still a delivery check.

Remaining runtime checks include cookie/proxy integration, live model access, concurrency, strict frontend build, exact evidence interpretation and hosted end-to-end behavior. Actual provider credentials, cloud credit eligibility and deploy cost have not been verified by document validation.

The cloud runbook proposes Neon PostgreSQL as the default, Supabase PostgreSQL as an alternative, and a route proxy with Google service identity. Provisioning requires the team's actual projects, permissions, secrets and verified provider configuration. The public deployment, migration job, scheduled execution and rollback checks remain implementation tasks.

## Backend skeleton implementation

Implemented on branch `feat/guardian-backend-skeleton` in incremental commits. The available runtime now includes the FastAPI application factory, liveness, safe JSON errors, request IDs, validated settings, lazy PostgreSQL engines, request-scoped sessions, Alembic scaffolding and a non-root Docker entry point.

| Check | Observed result |
| --- | --- |
| Backend behavior tests | 22 passed, including two real PostgreSQL 16 integration checks |
| Ruff lint and formatting | Passed |
| Dependency lock | `uv lock --check` passed |
| Migration scaffold | `alembic heads`, online upgrade and offline SQL generation ran successfully with no domain revisions yet |
| Linux image | Docker build completed with Python 3.12 and locked production dependencies |
| Container smoke | Health and JSON 404 served over HTTP using custom PORT 8123; runtime UID 10001 |
| Independent code review | No blocking findings; nonstandard HTTP-status fallback fixed with a RED-to-GREEN regression test |
| Windows launcher | `run.bat` launched the backend and health returned HTTP 200 on test port 8127 |
| Unix launcher | `bash run.sh` launched the backend in a Linux container, created the missing `.env`, and health returned HTTP 200 on container port 8128; macOS was not directly tested |
| Launcher syntax and line endings | Bash and PowerShell syntax checks passed; Git attributes retain LF for the Unix script and CRLF for the batch script |

The domain packages are initial boundaries. Product auth, transfers, the 19-table model/migration, live AI and cloud deployment remain subsequent milestones. Generated runtime OpenAPI currently describes the implemented health route; the full planned contract continues to define the future endpoints.

## 25 November documentation amendment

This revision implements the documentation-first instruction for bounded AI investigation and tracing. It does not implement backend business routes, models, migrations, AI/storage adapters, FE changes or cloud resources. The earlier skeleton test record remains historical and is not evidence for the new dossier behavior.

| Check | Observed result |
| --- | --- |
| Guardian API contract v1.1 | OpenAPI 3.1 validation passed with openapi-spec-validator |
| API compatibility | Same 32 operation IDs/methods and 28 paths; request bodies, parameters, auth and response references/statuses unchanged from eb91b32 |
| Response schemas | Existing schemas retained; only optional nullable dossier added to Analysis/Investigation and four new shared schemas |
| Examples | Seven inline JSON examples and two complete synthetic response fixtures passed JSON Schema validation with format checks |
| Dossier consistency | Fixture source IDs resolve; customer source/tool projection checked; operator trace fixture fits lookup -> access -> final in three model requests |
| Source support design | Private QuoteSupport/FactSupport binding and server-derived public source_ids specified; source binding distinguished from semantic correctness |
| Physical database | schema.sql unchanged from eb91b32; 19 tables/161-column definition and PK/UQ/FK/type baseline retained |
| Documentation links | All Guardian Markdown relative links resolve; no trailing whitespace |
| Deployment examples | All five Bash blocks pass bash -n; planned Neon S3 settings/secret references consistent; no cloud commands executed |
| Independent review | Important contradictions in tool-turn budget, fee-message support, private claim bindings, transfer source kind, error/replay handling, preview/publication and stale GCS text were corrected |

Validation used an isolated uv tool environment with openapi-spec-validator, jsonschema and PyYAML. It did not add runtime dependencies or change Backend/uv.lock. Inspecting provider availability, purchasing API credits, checking live Neon credentials and executing migrations/deployment remain separate implementation gates.

## 25 November contract 1.2 amendment

Documentation and contract only. Compared against `origin/dev` at `9168dc5` (contract 1.1.0).

| Check | Observed result |
| --- | --- |
| Guardian API contract v1.2 | OpenAPI 3.1 validation passed with openapi-spec-validator 0.9.0; info.version 1.2.0 |
| API compatibility | Same 28 paths and 32 operations; operation IDs and operation definitions identical to 1.1.0 |
| Schema changes | Only InvestigationSignal added; only ModelEvidence and InvestigationFinding changed. Their required lists and existing properties are unchanged; requested_action gained a description only |
| New field constraints | additional_actions rejects UNKNOWN and duplicates; signal rejects unknown codes; a finding without signal still validates |
| Examples and fixtures | Seven inline JSON examples and both updated fixtures pass JSON Schema validation with format checks; fixture source IDs resolve |
| Archive | openapi-1.0.0.yaml, openapi-1.1.0.yaml and both 1.1.0 fixtures are byte-identical to their Git sources; both archived contracts validate; archived fixtures validate against 1.1.0 |
| Earlier prose | In every existing Markdown file, each original line is still present, five of them with one inserted sentence. In openapi.yaml only the version line and one re-wrapped description line changed |
| Documentation | Relative links in changed Markdown resolve; no trailing whitespace in changed files |

The checks ran in a temporary virtual environment outside the repository with openapi-spec-validator 0.9.0, jsonschema 4.26.0 and PyYAML 6.0.4. No runtime dependency or lock file changed. These checks do not validate model behavior, the rule 1 direction field, which is still open, or any provider.

## 26 November contract 1.3 amendment

Compared against `311c683`, contract 1.2.0 merged into dev. 37 checks passed.

| Check | Observed result |
| --- | --- |
| Guardian API contract v1.3 | OpenAPI 3.1 validation passed; info.version 1.3.0 |
| API compatibility | Paths and all 32 operation definitions identical to 1.2.0; same schema names |
| Schema changes | Only ModelEvidence changed: claimed_transfer_direction added; required list and existing properties unchanged |
| New field | Rejects values outside INCOMING/OUTGOING/UNKNOWN; accepts all three; examples without it stay valid |
| Examples and fixtures | Seven inline examples and both fixtures validate; the analysis fixture claims OUTGOING |
| Archive | All seven archived files are byte-identical to their Git sources; archived 1.2.0 contract validates and its fixtures validate against it |
| Earlier prose | Every original line of changed Markdown files is still present; two have one inserted sentence. In openapi.yaml only the version line and two re-wrapped description lines changed |
| Documentation | Relative links resolve; no trailing whitespace |

This resolves the rule 1 open item recorded in the 1.2 entry above. These checks do not validate model behavior or any provider.
