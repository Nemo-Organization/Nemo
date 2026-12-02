# Guardian delivery pack

Guardian protects a customer before a transfer and helps an operator investigate the evidence behind recipient warnings. Refund impersonation is the primary contest scenario. This pack describes the implemented application and its acceptance requirements.

Status — API contract v1.7 adds sender-only behavioral baseline details to risk assessments; v1.6 added settled incoming receipts and same-sandbox transfers between customers. The judge suite CLI prepares ten private three-scenario bundles. Hosted HTTPS, staging provisioning and provider billing remain release checks.

## Reading order

| Document | Purpose |
| --- | --- |
| [Team brief](team-brief.md) | Shareable product scope, AI role, demo, assignments and changes in this revision |
| [Specification changes](CHANGELOG.md) | Revision history and what changed in the shared contract |
| [Product requirements](product-requirements.md) | User journeys, mandatory scope, state transitions, acceptance criteria |
| [Bounded AI investigation](ai-investigation.md) | Read-only tool allowlists, trust boundaries, run limits, dossier, UI and provider decisions |
| [Architecture](architecture.md) | Existing repository, module boundaries, trust boundaries, deployment |
| [Data model](data-model.md) | ERD, ownership, transaction rules, extension rules |
| [Database specification](database-specification.md) | All 21 tables and 174 columns, with types, nullability, defaults, keys and explanations |
| [PostgreSQL schema](schema.sql) | Executable current schema, keys, indexes and constraints |
| [OpenAPI contract](openapi.yaml) | Frontend/backend request and response agreement |
| [API examples](api-examples.md) | Concrete request sequence, acknowledgement and failure handling |
| [Scenarios and demo](scenarios.md) | Fixture blueprint, three-minute video, judge walkthrough |
| [User guide and UAT](uat-guide.md) | Role-based usage instructions, prerequisites and step-by-step acceptance cases |
| [v1.6 deployment handoff](release-1.6.md) | Build configuration, thirty-workspace provisioning and hosted smoke checks |
| [Bulk seed deployment notes](seed-deployment-notes.md) | Current v1.7 fixture recipe, source pinning, fresh judge batches and smoke isolation |
| [AI evaluation](evaluation.md) | Model output, baselines, held-out cases and failure handling |
| [Delivery plan](../superpowers/plans/2026-11-23-guardian.md) | Tasks, owners, exact files, interfaces, schedule and checks |
| [Backend API implementation plan](../superpowers/plans/2026-11-24-guardian-backend-api.md) | Detailed backend tasks, all 32 operations, transaction rules, tests and FE handoff gates |
| [Frontend integration notes](frontend-integration-notes.md) | Historical mock/contract differences, DTO mapping and integration sequence |
| [Cloud deployment](cloud-deployment.md) | Current GCP Cloud Run/Cloud SQL proposal and operator gates; cloud execution pending |
| [Agent prompts](agent-prompts.md) | Small implementation assignments with acceptance gates |
| [Decisions and expansion](decisions-and-expansion.md) | Assumptions, open dependencies and post-contest expansion |
| [Validation record](validation.md) | Checks already performed and implementation checks still pending |

## Implementation baseline

- Current source contract — OpenAPI v1.7.0, 39 operations across 34 paths. See [Backend README](../../Backend/README.md) for provisioning, judge authentication and transfer receipts.
- Current frontend — Next.js App Router, React, TypeScript, Tailwind and next-intl; sign-in, role-based navigation and customer/operator workflows are integrated with the API in source.
- Runtime/deployment — The v1.6 web/API passed local receiver browser checks and real development-provider/storage UAT. The [live report](results/2026-12-01-live-uat.md) distinguishes functional passes, the initial AI narrative defect and its retest. Hosted Cloud SQL/GCS, HTTPS and production credentials remain separate release gates. See the [validation record](validation.md).
- Hosting design — GCP Cloud Run and Cloud SQL PostgreSQL are the judging target; Neon is development only. Next.js and FastAPI retain a same-origin browser path. The [cloud plan](cloud-deployment.md) records container, connectivity and private Cloud Storage preparation; no GCP resources have been provisioned by this change.
- Contest theme — Anti-Fraud. AI interprets evidence and selects bounded read-only verification steps, returning validated source-linked dossiers. Exact system tracing supports investigation. Server code authenticates users, calculates money and enforces human-approved decisions.
- Customer and operator are the two application roles. The demo controller only manages synthetic scenarios.
- All payment balances, orders, partners and financial outcomes in the contest build are synthetic. Runtime behavior, database writes, permission checks and risk decisions require environment-specific acceptance; the current local evidence does not establish hosted release readiness.

## Decisions made for this pack

These choices make the design concrete and can be revised before implementation.

1. A verified recipient restriction can be `WARN` or `HOLD`. Only an authorized operator creates it.
2. Behavioral anomalies produce warnings. A new report alone creates a review item.
3. A held transfer reserves funds for 15 minutes by default. Cancellation, rejection or expiry releases the reservation. Operator clearance requires a fresh customer confirmation before execution.
4. Uploads accept PNG/JPEG/WebP up to 5 MiB. A vision-capable provider handles image transcription and interpretation through one adapter.
5. A draft does not reserve funds. The first confirmation attempt re-evaluates risk and either executes or enters a hold atomically.
6. System tracing matches issued reference codes and corroborating access records. Partner attribution remains a hypothesis.
7. Core scope includes operator-approved notifications to customers in an evidenced batch. Partner suspension, policy replay and account-wide receive-only controls are expansion work.

## Contract authority

Product requirements define behavior. `openapi.yaml` defines the external payloads. `schema.sql` defines storage constraints. The data-model document defines transactions that SQL constraints alone cannot enforce. Update all affected documents in the same change when a contract changes. FastAPI-generated OpenAPI must match the agreed paths, fields and enums. Framework metadata and generated schema names may differ.

`Frontend/` and `Backend/` keep their existing casing. Local documents under the separate `refund-shield` folder describe earlier product variants. Reuse a behavior only after comparing it to this pack.

## Submission

Target submission is 3 December 2026 at 23:59:59 Asia/Bangkok. Deliver a live URL with isolated demo sessions, a one-page A4 PDF guide, a source ZIP with a reproducible README and asset disclosures, a description PDF of at most ten slides, and an MP4 of at most three minutes. Prepare and verify the actual deployed version before recording.

Fresh risk fixtures and their live-payment acceptance procedure are described in [scenarios](scenarios.md) and the [UAT guide](uat-guide.md). Provision from one recorded release and keep judge workspaces untouched by smoke tests.
