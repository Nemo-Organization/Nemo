# Guardian backend

FastAPI foundation for Nemo's Guardian anti-fraud application. Python 3.12, Pydantic settings, SQLAlchemy/psycopg, Alembic and a locked uv environment.

## Current implementation

- `GET /api/v1/health` returns `{"status":"ok"}` without contacting PostgreSQL or an AI provider.
- Responses include a server-generated `X-Request-ID` and `Cache-Control: no-store`.
- HTTP, validation and unexpected errors use the shared JSON error envelope with safe public messages.
- `create_app(settings)` supports isolated test instances and lifespan-managed database engines.
- Request-scoped sessions close and roll back uncommitted work. Top-level services own commits; helpers only flush.
- Schema: SQLAlchemy models for the 21 tables in `app/models.py`; `0001_guardian` freezes the initial schema and `0002_judge_auth` adds credential-bound judge identities and login throttling.
- Contract DTOs: `app/api/schemas.py` mirrors every JSON schema in OpenAPI v1.5; a test fails when they drift apart.
- Authentication: `GET /api/v1/auth/mode`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout` and `GET /api/v1/me`. Judge login revokes the prior actor session; demo mode retains the scenario and actor picker. See [Judge provisioning](#judge-provisioning).
- Customer reference lists (Task 4): `GET /api/v1/recipients` (listRecipients) and `GET /api/v1/orders` (listOrders), paginated with `limit` (1-100, default 20) and `offset` (>= 0).
- Transfers and risk (Tasks 5-7): createTransfer, getTransfer, listTransfers, assessTransfer, confirmTransfer and cancelTransfer. See [Transfers and holds](#transfers-and-holds).
- Hold review and refunds (Task 8): listHolds, getOpsHold (`GET /api/v1/ops/holds/{id}`) and reviewHold for operators, and settleDemoRefund for the demo controller.
- Private evidence and bounded AI analysis (Task 9): createAnalysis (`POST /api/v1/analyses`), listAnalyses (`GET /api/v1/analyses`), getAnalysis (`GET /api/v1/analyses/{id}`), getEvidence (`GET /api/v1/analyses/{id}/evidence`), and `linked_analysis` on `getOpsHold`.

- Reports and decisions (Tasks 10-11): createReport, listOwnReports, listOpsReports, getOpsReport, reviewReport, listRestrictions (including recipient filtering), createRestriction and revokeRestriction.
- Exact trace and bounded Ops investigation (Task 12): traceReport and investigateReport, with immutable replay snapshots, validated related-report quotes, four read-only tools and no automatic policy or notice actions.
- Notices and audit (Task 13): previewNotice, publishNotices, listNotifications, markNoticeRead and listAudit. Publication requires a resolved report and a trace-matched batch; identical retries create no duplicates and changed copy returns 409.
- Maintenance (Task 14): `python -m app.maintenance` performs transfer expiry, abandoned-run recovery and retryable private-object/sandbox cleanup.

All **39 OpenAPI v1.7.0 operations across 34 paths** are implemented, including judge login/logout, Ops refund settlement and incoming transfer receipts. The database has 21 tables / 174 columns with migration head `0002_judge_auth`. Product requirements, schema and API contract live in [the delivery pack](../docs/guardian/README.md).

Whole-contract acceptance validates the live OpenAPI document and actual HTTP response bodies against the shared schemas. It exercises the primary journey, failed/timed-out AI variants, false-positive correction and independent concurrent sandboxes on disposable PostgreSQL. Deterministic injected AI/storage adapters prove backend behavior; frontend proxy/browser integration, hosted deployment and live provider/storage verification are separate gates.

## Maintenance and recovery

Use the separate cleanup-owner database credential and private storage configuration when running this command in the intended environment:

```text
uv run python -m app.maintenance
```

The command releases due transfer reservations through the shared account-first locking routine, marks abandoned PENDING AI runs TIMED_OUT after 120 seconds, and purges sandboxes only after expiry plus a 24-hour grace period. Completed AI runs are never overwritten. Object keys are saved before upload, while evidence stays unavailable until upload is confirmed. Cleanup deletes private objects before database rows and retains the sandbox/key rows for retry if an object deletion fails. Storage calls run outside database transactions.

Output is redacted JSON with `expired_transfers`, `timed_out_runs`, `purged_sandboxes`, `deleted_objects` and `failed_sandboxes`. Exit status is 0 for success, 1 for incomplete cleanup or dependency failure, and 2 for an unconfigured database. Repeated or overlapping runs converge. There is no HTTP cleanup endpoint.

For Cloud Run, configure `guardian-maintenance` from the backend image with command `python` and arguments `-m,app.maintenance`. Inject its separate Cloud SQL `DATABASE_URL`, `EVIDENCE_BUCKET` and the actual `EVIDENCE_S3_*` settings in the configuration table below. Hosted private GCS interoperability or a native adapter must pass the cloud runbook's storage gate before judging. An authorized operator can invoke the prepared job with:

```text
gcloud run jobs execute guardian-maintenance --region=REGION --wait
```

The Scheduler invocation is an authenticated OAuth POST to `https://run.googleapis.com/v2/projects/PROJECT_ID/locations/REGION/jobs/guardian-maintenance:run` with `{}` as its body, scheduled every minute in Asia/Bangkok. The [cloud runbook](../docs/guardian/cloud-deployment.md#7-expiry-and-retention-job) describes identities and provisioning. These instructions prepare the job; this implementation does not deploy or execute it.

## Frontend handoff

Keep the same-origin proxy, both HttpOnly cookies and all `Set-Cookie` headers. Bootstrap returns controller and actor CSRF tokens; actor selection returns a fresh actor token and `/me` restores it. Use controller CSRF only for selection/refund settlement and actor CSRF for other mutations. Every mutation requires the exact configured Origin. Browser-supplied actor, role and sandbox headers grant no authority.

Consume snake_case wire DTOs and preserve required nullable fields. Lists use limit/offset and total before slicing. On `ACKNOWLEDGEMENT_REQUIRED`, display the returned current assessment and ask for a new acknowledgement; a new HOLD always wins. On other state/idempotency conflicts, refetch authoritative state rather than silently changing an immutable instruction. A report never automatically restricts a recipient, and READY never means money was sent.

Investigation replay uses the same POST and client key; it reuses saved sources without another model call. Only an explicit rerun gets a new key. Clear cached actor data on selection. Notice preview can precede resolution; publication requires resolution and a matched batch. Marking an owned notice read preserves its first timestamp. Private images are available only through the authenticated evidence endpoint. See [validation](../docs/guardian/validation.md) for observed checks and the delivery commit range.

### Local quickstart for Frontend developers

Keep `PUBLIC_APP_ORIGIN=http://localhost:3000` in `Backend/.env` and choose one of two ways to run the API on `http://localhost:8080`:

1. **Docker (recommended — zero Python/Tesseract setup, includes Vietnamese OCR `AI_OCR_ENABLED=true` by default):**
   - Ask the team for the private development `Backend/.env` (contains the Neon dev `DATABASE_URL`, `EVIDENCE_*` storage vars, and `AI_PROVIDER=bedrock_proxy` / `AI_MODEL` / `AI_PROXY_URL` / `AI_API_KEY`).
   - From the repository root (`-e AI_OCR_ENABLED=true` ensures container OCR stays enabled even if your local `.env` copied `AI_OCR_ENABLED=false` from `.env.example`):
     ```powershell
     docker build -t guardian-backend:local Backend
     docker run --rm --env-file Backend/.env -p 8080:8080 -e PORT=8080 -e AI_OCR_ENABLED=true guardian-backend:local
     ```
2. **Native Python (`run.bat` / `bash run.sh` — works without installing Tesseract):**
   - Run `uv sync --locked` once inside `Backend/`, put the development `Backend/.env` in place, run `uv run alembic upgrade head` if pointing at an empty DB, then start with `run.bat` (Windows) or `bash run.sh` (macOS/Linux).
   - **What works with minimal `.env`:** With only `DATABASE_URL`, all money, hold, report, restriction, trace, notice and audit flows work end-to-end; AI analysis/investigation routes additionally need `AI_*` (and `EVIDENCE_*` for screenshot uploads).
   - **OCR on host:** Bare Python defaults to `AI_OCR_ENABLED=false` (screenshot analysis runs in vision-only mode without installing Tesseract). To enable hybrid Vietnamese OCR natively on your machine, install Tesseract + the `vie` traineddata (`brew install tesseract tesseract-lang` on macOS, or `scoop install tesseract` plus `vie.traineddata` and `AI_OCR_TESSDATA_DIR=<dir>` on Windows), then set `AI_OCR_ENABLED=true` in `Backend/.env`.

Once `http://localhost:8080/api/v1/health` returns `{"status":"ok"}`, start `Frontend/` on `http://localhost:3000` (`npm run dev`).

## Start on Windows, macOS or Linux

From `Backend/`, choose the launcher for your operating system. The Python environment must already be installed using the one-time setup below.

| Terminal | Daily start command |
| --- | --- |
| Windows CMD | `run.bat` |
| Windows PowerShell | `.\run.bat` or `.\run.ps1` |
| macOS / Linux terminal | `bash run.sh` |

For this Windows checkout, CMD can run the following.

```bat
cd /d "D:\Momo Tech Day\Nemo\Backend"
run.bat
```

PowerShell can run the following.

```powershell
cd "D:\Momo Tech Day\Nemo\Backend"
.\run.bat
```

On macOS/Linux, adjust the checkout location.

```bash
cd /path/to/Nemo/Backend
bash run.sh
```

Open `http://localhost:8080/docs`, expand GET `/api/v1/health`, choose **Try it out** and **Execute**. Expected response is `{"status":"ok"}`. Keep the terminal open and press Ctrl+C to stop. Stop an earlier backend on port 8080 before starting another instance.

### One-time setup for a fresh checkout

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) using the official instructions for the operating system, then open a new terminal. In `Backend/`, run this command on Windows, macOS or Linux.

```text
uv sync --locked
```

uv installs the project's locked dependencies into `.venv`, using Python 3.12 or its managed Python installation. Each teammate runs this on their own machine. Do not copy a Windows `.venv` to a Mac or the reverse. After checkout or dependency changes, run `uv sync --locked` again.

The launchers create `.env` from `.env.example` only when missing and preserve existing configuration. Set the private database URL there, then run the launcher again. The `.bat` option also works from PowerShell without changing its script execution policy.

## What the commands mean

| Name | Purpose |
| --- | --- |
| FastAPI | Framework defining the backend APIs |
| Uvicorn | HTTP server running the FastAPI application; installed with the project |
| uv | Dependency and Python-environment manager, similar to npm; `uv sync --locked` installs the agreed versions |
| `.venv` | Isolated Python interpreter and project libraries |
| `run.bat` / `run.ps1` / `run.sh` | Platform launchers for the same backend |
| Docker | Container packaging used for deployment and optional local DB testing |

For optional automatic reload while editing, use `uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8080`. The one-command launcher is sufficient for ordinary startup.

Implemented operations are at `/openapi.json`. The full planned contract is `../docs/guardian/openapi.yaml`.

## Where PostgreSQL runs

| Environment | Database location | Backend configuration |
| --- | --- | --- |
| Everyday development | Dedicated Neon development branch/database | Private `.env` contains that branch's TLS connection URL |
| Shared online demo | GCP Cloud SQL for PostgreSQL | Planned Cloud Run attachment and Secret Manager credentials; see the cloud runbook |
| Backend integration tests | Dedicated disposable PostgreSQL database | `TEST_DATABASE_URL`, isolated from development and the live demo |
| Alternative development provider | Supabase PostgreSQL | Development only; use a direct connection or session pooler and retain TLS |

Neon is for development. The agreed judging deployment keeps PostgreSQL on GCP through Cloud SQL, with separate runtime, migration and maintenance users. Cloud resources have not been provisioned by this change; follow the [GCP deployment plan](../docs/guardian/cloud-deployment.md) and verify project permissions and actual service costs before deployment.

### Connect Neon or Supabase for development

1. Create a project in the selected provider. Choose a region close to the Cloud Run service where available.
2. Obtain the development connection string through the provider console. Do not reuse this development database for the GCP judging deployment.
3. For Neon, start with a direct connection. For Supabase, use direct PostgreSQL when reachable, otherwise the session pooler. Verify IPv4/IPv6 reachability and connection limits.
4. Open the private `.env` created by the launcher. Change `postgresql://` in the copied string to `postgresql+psycopg://` and retain the actual host, port, database and TLS query parameters.

```dotenv
DATABASE_URL=postgresql+psycopg://USER:URL_ENCODED_PASSWORD@HOST:5432/DATABASE?sslmode=require
```

URI-encode special characters in the password. Keep credentials in `.env` or Secret Manager. The backend uses SQLAlchemy/psycopg directly. Supabase client API keys are not database passwords.

5. Restart with the launcher for your OS after changing `.env`. Liveness works before a database is configured. The database-query example below uses PowerShell; other shells can run the same Python statements in an interpreter started with `uv run python`.

The migration owner and runtime application role should be separate for the hosted demo. The direct migration URL is supplied to the migration job. Direct/session connections are the initial baseline. A transaction pooler needs a deliberate compatibility check before use because advisory-lock lifetime, prepared statements and migration behavior depend on the mode. Guardian uses transaction-scoped advisory locks in its planned money services.

For Supabase, ensure application tables are not exposed through an unprotected Data API. Configure its exposed schemas/RLS appropriately or disable the unused Data API. The browser accesses the FastAPI backend; it does not receive DB credentials.

This repository does not provision a provider project. After setting `DATABASE_URL`, create the schema with `uv run alembic upgrade head`.

### Start a local database

Install/start Docker Desktop. This example creates an empty PostgreSQL database with a persistent local volume. The credentials shown are development-only. Port 5433 on the host maps to 5432 inside PostgreSQL, leaving a separately installed local PostgreSQL free to use its normal port.

```powershell
docker run -d --name guardian-postgres -e POSTGRES_USER=guardian -e POSTGRES_PASSWORD=guardian-local -e POSTGRES_DB=guardian -p 127.0.0.1:5433:5432 -v guardian-pgdata:/var/lib/postgresql/data postgres:16-alpine
docker exec guardian-postgres pg_isready -U guardian -d guardian
```

Wait for `accepting connections`. On later days use `docker start guardian-postgres`. To stop this database use `docker stop guardian-postgres`. The named `guardian-pgdata` volume retains data when the container stops. The POSTGRES_USER/PASSWORD/DB initialization settings take effect when the data volume is empty; changing the command later does not reset existing credentials.

Edit `Backend/.env` and add this connection line.

```dotenv
DATABASE_URL=postgresql+psycopg://guardian:guardian-local@127.0.0.1:5433/guardian
```

Restart the backend after editing `.env`. To verify an actual database connection, run the following from `Backend/`.

```powershell
@'
from sqlalchemy import text
from app.db import create_database_engine
from app.settings import Settings

engine = create_database_engine(Settings())
try:
    with engine.connect() as connection:
        print(connection.execute(text("SELECT 1")).scalar_one())
finally:
    engine.dispose()
'@ | uv run python -
```

Expected output is `1`. A successful liveness response only proves the API process is running; use this database query to confirm connectivity.

Then create Guardian's schema and check the revision.

```powershell
uv run alembic upgrade head
uv run alembic current
```

`alembic current` should print `0002_judge_auth (head)`. Running `upgrade head` again changes nothing.

### Hosted deployment

The [cloud runbook](../docs/guardian/cloud-deployment.md) plans Cloud Run for the frontend/backend and Cloud SQL PostgreSQL on GCP. Neon remains the development environment. The current evidence adapter is S3-compatible; the GCP plan explicitly tracks its Cloud Storage integration and container packaging gaps.

The API and migration/maintenance jobs use their own database credentials. Cloud SQL connectivity, service identities, Secret Manager access and hosted UAT must be configured and verified on the team's GCP project. The deployment plan is not evidence of a running cloud environment.

## Configuration

Settings load environment variables and optional `.env` in the working directory. Environment values take precedence. Keep credentials out of source control.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Development, test or production |
| `GUARDIAN_AUTH_MODE` | `demo` | `demo` keeps the scenario/actor picker; `judge` enables pre-issued credentials and disables demo controls |
| `PORT` | `8080` | Listener used by `python -m app` and Cloud Run |
| `PUBLIC_APP_ORIGIN` | `http://localhost:3000` | Exact browser origin every mutation's `Origin` header must equal; also decides the cookie Secure flag |
| `DATABASE_URL` | Unset | `postgresql+psycopg://...`, masked in settings output |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_CONNECT_TIMEOUT` | `3`, `2`, `10` | Bounded connections with pre-ping and Neon cold-start connect timeout (seconds) |
| `EVIDENCE_BUCKET`, `EVIDENCE_S3_ENDPOINT`, `EVIDENCE_S3_REGION`, `EVIDENCE_S3_ACCESS_KEY_ID`, `EVIDENCE_S3_SECRET_ACCESS_KEY` | Unset / `auto` | Private S3-compatible evidence object storage (Neon Object Storage target, SigV4 + path-style); masked secrets |
| `AI_PROVIDER`, `AI_MODEL`, `AI_CUSTOMER_MODEL`, `AI_OPS_MODEL`, `AI_API_KEY`, `AI_PROXY_URL` | Unset | Pluggable vision/text provider (`bedrock_proxy`, `bedrock`, `openai_compatible`); `AI_CUSTOMER_MODEL`/`AI_OPS_MODEL` optionally override `AI_MODEL` per role without cross-model auto-fallback; `AI_PROXY_URL` holds the Lambda proxy URL or OpenAI-compatible base URL, and `AI_API_KEY` holds the proxy secret or provider key (masked) |
| `BEDROCK_REGION`, `BEDROCK_ACCESS_KEY_ID`, `BEDROCK_SECRET_ACCESS_KEY`, `BEDROCK_SESSION_TOKEN` | `ap-southeast-1` / Unset | Direct AWS Bedrock Converse credentials (kept strictly separate from `EVIDENCE_S3_*`) |
| `AI_TIMEOUT_SECONDS`, `AI_MAX_MODEL_REQUESTS`, `AI_OPS_MAX_MODEL_REQUESTS`, `AI_MAX_TOOL_CALLS`, `AI_MAX_OUTPUT_TOKENS` | `20`, `3`, `5`, `4`, `1600` | Shared deadline, Customer (3) and Ops (5) request caps with enforced no-tool finalization, and bounded tool/output caps |
| `AI_MAX_IMAGE_BYTES`, `AI_MAX_TEXT_CHARS` | `5242880`, `12000` | Multipart image (5 MiB, PNG/JPEG/WebP) and text length caps |
| `AI_OCR_ENABLED`, `AI_OCR_LANG`, `AI_OCR_TIMEOUT_SECONDS`, `AI_OCR_TESSDATA_DIR` | `false` (`true` in Docker), `vie`, `3.0`, Unset | In-memory Tesseract Vietnamese OCR attached alongside the original screenshot as untrusted user data (`Backend/Dockerfile` sets `AI_OCR_ENABLED=true`; set `AI_OCR_ENABLED=false` to disable -> `DISABLED`; falls back to vision-only if unavailable/timed out/empty) |
| `SANDBOX_TTL_SECONDS` | `86400` | Demo sandbox lifetime |
| `SESSION_TTL_SECONDS` | `86400` | Controller/actor session lifetime, capped at the sandbox expiry |
| `HOLD_TTL_SECONDS` | `10800` | Review deadline of a held transfer (3 hours) |
| `DRAFT_TTL_SECONDS` | `1800` | Draft lifetime |
| `ASSESSMENT_TTL_SECONDS` | `300` | How long an assessment can be acknowledged |
| `AI_SANDBOX_HOURLY_LIMIT` | `20` | Customer analysis logical-run limit per sandbox per hour |
| `GROUP_SANDBOX_HOURLY_LIMIT` | `5` | Operator investigation logical-run limit per sandbox per hour |
| `AI_DAILY_GLOBAL_LIMIT` | `300` | Global daily cap on actual outbound model requests across sandboxes |

A configured DB creates a lazy engine during lifespan. Liveness stays available when that DB is unreachable. Endpoints that need the database return 503 `SERVICE_UNAVAILABLE` when `DATABASE_URL` is not set. The origin setting is validated here and enforced on every mutation (see below). The app adds no CORS policy; the frontend reaches the API through a same-origin proxy.

## Judge provisioning

The judging deployment uses `GUARDIAN_AUTH_MODE=judge`. Local development defaults to `demo`. From `Backend/`, generate one suite for ten judges. Set the expiry to an explicit date-time with a UTC offset that covers judging and its buffer. Apply the suite with a provisioning database credential that can write fixtures and judge accounts, after confirming the database target and applying migrations.

```text
uv run python -m app.provision_judge_suite generate --batch techday-2026 --expires-at 2026-12-13T00:00:00+07:00 --out <new-private-directory-outside-repository>
uv run python -m app.provision_judge_suite apply --suite <same-private-directory>
```

`suite.json` maps bundle indexes `01`–`10` to the same workspace index in each of the three scenario batches. Each bundle has one `MAIN_REFUND`, one `FALSE_POSITIVE` and one `INSUFFICIENT_EVIDENCE` sandbox. Each sandbox contains six sign-ins for Linh, An, Binh, Mai, Corner Cafe and Ops. The suite has 30 sandboxes and 180 credential pairs. After `apply` reports success, send each judge only their corresponding `judge-01.json` through `judge-10.json` handout and the verified UAT URL. The three scenario manifests are for operators applying the suite.

The suite directory must be new and its parent must already exist outside the repository. Use an operator-only parent directory. On POSIX the command creates the directory with mode `0700` and files with mode `0600`. On Windows use a private parent folder and verify access in the folder's Security settings. Manifests and handouts contain plaintext passwords. Keep them outside Git, `.env`, support tickets and logs. Deliver handouts through the organizer's approved private channel. The CLI prints counts and safe diagnostics.

Each scenario batch applies transactionally. If an apply stops partway through the suite, fix the reported issue and retry using the same directory. Reapplying verifies existing bindings and credentials without reseeding or restoring balances. Conflict with an issued batch fails without changing that batch. Login and reload use the existing workspace until its expiry. Maintenance can remove expired sandbox data after the 24-hour retention grace. For a fresh run, generate and apply a suite with a new batch name and a new private directory.

For a single scenario, `app.provision_judges` still supports `generate --batch <batch> --count <count> --scenario <scenario> --expires-at <iso8601> --out <private-file>` and `apply --manifest <same-private-file>`. New manifests issue six actors. Previously issued five-actor manifests still apply and reapply with their original account ownership and data.

## Demo sessions

`POST /api/v1/demo/sessions` with `{"scenario": "MAIN_REFUND"}` (or `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`) seeds a fresh isolated sandbox from server-held fixtures (`app/demo/fixtures.py`) in one transaction. It sets two opaque HttpOnly cookies, `guardian_demo` (demo controller) and `guardian_session` (actor, initially Linh), and returns both CSRF tokens in the 201 Bootstrap body. The database stores only SHA-256 hashes of the cookies and CSRF tokens.

| Rule | Behavior |
| --- | --- |
| Origin | Every mutation, including bootstrap, requires `Origin` exactly equal to `PUBLIC_APP_ORIGIN`; otherwise 403 `ORIGIN_DENIED` |
| CSRF | `X-CSRF-Token` must match the endpoint's own credential: controller token for `/demo/*` controls, actor token for customer/operator actions; otherwise 403 `CSRF_FAILED` |
| Session | Missing, unknown, revoked or expired session, or an expired sandbox: 401 `SESSION_EXPIRED` |
| Actor selection | `POST /demo/actors/select` with `{"actor_id": ...}` issues a new actor cookie and CSRF token and revokes the presented actor cookie. An actor outside the controller's sandbox is 404 `NOT_FOUND` |
| Access mode | In judge mode, demo session creation, actor selection and demo refund settlement are denied even with an older valid controller cookie. Use `/auth/login`, `/auth/logout` and the Ops settlement route instead |
| `/me` | Returns the actor, its accounts with masked identifiers and the same actor CSRF token, re-derived from the cookie without changing state. Ops gets its identity and no accounts |
| Role | `/recipients` and `/orders` are CUSTOMER-only: an authenticated operator gets 403 `FORBIDDEN` |
| `/recipients` | Ownerless accounts and other customers' accounts in the same sandbox, excluding any account belonging to the caller. Identifiers are masked. Results are ordered by display_name then ID |
| `/orders` | The caller's own orders with nested refund or null, newest `fee_verified_at` first (unknown last) then ID descending. An unknown fee is `null`, distinct from a verified `0` |
| Cookies | HttpOnly, SameSite=Lax, Path=/, Max-Age up to 24 hours. Secure unless `PUBLIC_APP_ORIGIN` is `http://` on localhost/127.0.0.1/::1 outside `APP_ENV=production` |

Browsers set `Origin` themselves. To try these operations in Swagger at `http://localhost:8080/docs`, start the backend with `PUBLIC_APP_ORIGIN=http://localhost:8080`. A manual client sends the header explicitly, for example `curl -i -X POST http://localhost:8080/api/v1/demo/sessions -H "Origin: http://localhost:3000" -H "Content-Type: application/json" -d '{"scenario":"MAIN_REFUND"}'`.

## Transfers and holds

All amounts are integer VND. Every mutation needs the Origin and the actor CSRF token described above. Money rules come from `docs/guardian/data-model.md`.

| Operation | Behavior |
| --- | --- |
| `GET /transfers` | Defaults to `OUTGOING` and returns transfers sent by the current customer. `direction=INCOMING` returns only settled receipts into owned accounts, with masked sender identity. Transfer detail and commands remain sender-owned |
| `POST /transfers` (createTransfer) | CUSTOMER only. The sender must be the caller's wallet and the recipient must come from `/recipients`; otherwise 404. Sending to yourself is 422. A new draft is 201 and reserves nothing. Repeating the same `client_request_id` with the same fields is 200 with `replayed: true`; with different fields it is 409 `IDEMPOTENCY_CONFLICT` |
| `POST /transfers/{id}/assess` | Behavioral rule: at least five settled outgoing transfers in the last 30 days, and an amount of at least three times the median and at least 2,000,000 gives WARN. Fewer samples give `INSUFFICIENT_HISTORY`. An active recipient restriction gives WARN or HOLD. The assessment lasts `ASSESSMENT_TTL_SECONDS` and changes no money |
| `POST /transfers/{id}/confirm` | Re-checks risk at confirmation time. HOLD reserves the amount once and sets `RISK_HELD` with a `HOLD_TTL_SECONDS` deadline. WARN needs a current `acknowledged_assessment_id`; otherwise 409 `ACKNOWLEDGEMENT_REQUIRED` with a fresh `error.assessment`. ALLOW or an acknowledged WARN writes one debit and one credit. Too little available money is 409 `INSUFFICIENT_FUNDS`. Confirming again returns the stored result |
| `POST /transfers/{id}/cancel` | Releases a reservation exactly once. Cancelling again returns the same result |
| `GET /ops/holds`, `POST /ops/transfers/{id}/review` | OPERATOR only. APPROVE sets `READY` without moving money and keeps the original deadline; the customer must confirm again. REJECT releases the reservation. A new restriction before reconfirmation holds the transfer again without a second reservation |
| `POST /demo/refunds/{id}/settle` | Demo mode only. Controller credits an approved refund once, even while an outgoing transfer is held |
| `POST /ops/refunds/{id}/settle` | Judge mode only. OPERATOR credits an approved refund once with actor attribution; customer sessions and other sandboxes are denied |

Deadlines use database time. `/me`, transfer reads, the hold queue and every command first expire due drafts and holds, so an expired reservation never authorizes a payment. Writers take locks in one order: the recipient advisory lock, then account rows sorted by ID, then transfer rows sorted by ID.

## Source layout

```text
app/
  __main__.py       Environment-configured listener
  main.py           App factory, lifespan and routers
  settings.py       Validated environment and masked secrets
  errors.py         Public error envelope and handlers
  middleware.py     Request IDs and no-store headers
  health.py         Liveness route
  db.py             Metadata, engine factory and request sessions
  models.py         SQLAlchemy mappings for the 21 tables
  api/              Contract DTOs and pagination
  auth/             Hashed sessions, Origin/CSRF checks, roles and /me
  demo/             Scenario fixtures, sandbox bootstrap, reference lists and refund settlement
  transfers/        Drafts, confirmation, cancellation, locking and expiry
  risk/             Behavioral and recipient risk evaluation
  operations/       Hold review, reports, recipient restrictions, batch notices and audit projection
  evidence/         Image decoding/validation, S3 evidence adapter and authenticated evidence route
  investigation/    Pluggable vision/text provider adapters, bounded runner, customer/Ops read-only tools, exact trace, grouping, citation validator, quotas and analysis routes
  maintenance.py    One-shot expiry, stale-run timeout and expired-sandbox cleanup CLI (`python -m app.maintenance`)
migrations/
  env.py            Migration runtime; accepts -x url=... or a test connection
  script.py.mako    Revision template
  versions/         0001_guardian baseline and 0002_judge_auth
```

## Verification

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run alembic heads
```

The default suite skips PostgreSQL integration checks unless `TEST_DATABASE_URL` points to a dedicated disposable database. The rollback test creates and removes `skeleton_session_probe`. Run this only against a test database. With the local container above, create a separate test database once.

```powershell
docker exec guardian-postgres createdb -U guardian guardian_test
$env:TEST_DATABASE_URL = 'postgresql+psycopg://guardian:guardian-local@127.0.0.1:5433/guardian_test'
uv run pytest -q
$env:TEST_DATABASE_URL = $null
```

If `guardian_test` already exists, reuse it. Keep the integration test URL separate from the database used for the live demo.

The schema tests drop and recreate the `public` schema of `TEST_DATABASE_URL`, then apply the migrations. They refuse to run when the database name does not contain `test`, and they never read `DATABASE_URL` from `.env`. To apply migrations to an explicit database without `.env`, pass the URL: `uv run alembic -x url=<url> upgrade head`.

`alembic heads` reports `0002_judge_auth`. Revision `0001_guardian` freezes the initial schema; `0002_judge_auth` adds judge accounts, session binding and bounded login-rate state. Migration jobs use separate database-user credentials and do not require an AI key.

### Continuous integration

[`backend-ci.yml`](../.github/workflows/backend-ci.yml) runs on pull requests and pushes to `dev` and `master` that change `Backend/`, `docs/guardian/openapi.yaml` or `docs/guardian/schema.sql`. It can also be started manually from the Actions tab.

| Job | Checks |
| --- | --- |
| Lint, contract, tests and migrations | `uv sync --locked`, `uv lock --check`, ruff check and format, OpenAPI validation, the full pytest suite on a PostgreSQL 16 service container (any skipped test fails the job), then downgrade, upgrade twice and offline SQL generation |
| Container image and health smoke | Builds `Backend/Dockerfile`, starts it and checks `{"status":"ok"}` from `/api/v1/health` as UID 10001, `tesseract --list-langs` includes `vie`, default `AI_OCR_ENABLED=true` extracts `"Mã hồ sơ"` and `"A-017"` from `tests/fixtures/ocr_smoke_vie.png` via stdin, and `-e AI_OCR_ENABLED=false` returns `DISABLED` |

The workflow has read-only repository permission and uses no secrets. It does not deploy.

## Container

Run from the repository root.

```powershell
docker build -t guardian-backend:local Backend
docker run --rm -p 8080:8080 -e PORT=8080 guardian-backend:local
```

The image runs as an unprivileged user, installs locked runtime dependencies and includes Alembic, so a migration job can run `alembic upgrade head` from the same image. Inject secrets through the deployment environment. [Cloud deployment plan](../docs/guardian/cloud-deployment.md) describes the planned public Next frontend, private API, managed database and scheduled jobs.

For backend and PostgreSQL running in separate Docker containers, put both on the same network and use the database container name as the host. Run these commands from the repository root after creating `guardian-postgres` above. Create/connect the network once.

```powershell
docker network create guardian-local
docker network connect guardian-local guardian-postgres
docker run --rm --network guardian-local -p 8080:8080 -e PORT=8080 -e DATABASE_URL=postgresql+psycopg://guardian:guardian-local@guardian-postgres:5432/guardian guardian-backend:local
```

Inside the backend container, `guardian-postgres:5432` reaches the database container. A backend running directly on your computer uses `127.0.0.1:5433` instead. Stop any earlier backend bound to 8080 before starting another one.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `uv` is not recognized | Install uv using its official instructions, reopen PowerShell, or use the existing `.venv` interpreter command |
| `No module named app` | Run from `Backend/` after installing dependencies |
| Address already in use | Stop the existing backend process or choose another port |
| `Connection refused` on DB query | Check Docker Desktop, container status, `pg_isready`, port 5433 and the URL in `.env` |
| Password authentication failed | Use the credentials that initialized the persistent volume; later environment changes do not replace them |
| Health succeeds but tables are missing | Liveness does not check tables; run `uv run alembic upgrade head` against that database |
| A mutation returns 403 `ORIGIN_DENIED` | The `Origin` header must equal `PUBLIC_APP_ORIGIN` exactly; see [Demo sessions](#demo-sessions) for Swagger and curl |
| Container cannot reach DB at localhost | Use the shared Docker network and `guardian-postgres:5432` when both run in containers |

## AI and evidence status

The approved [AI investigation design](../docs/guardian/ai-investigation.md) defines bounded read-only function calling and optional dossier responses for the Analysis/Investigation APIs. [Guardian API contract v1.7 (OpenAPI 3.1)](../docs/guardian/openapi.yaml) defines all 39 operations across 34 paths; earlier versions are in [the archive](../docs/guardian/archive/README.md).

Task 9 implements:
- Private evidence upload/decoding validation (PNG/JPEG/WebP, 5 MiB cap, decompression-bomb guard), unguessable scoped object keys, an explicit SigV4 path-style S3 adapter (`S3EvidenceStore`) targeting Neon Object Storage, and authenticated owner/same-sandbox-operator bytes delivery (`GET /api/v1/analyses/{id}/evidence`).
- Bounded read-only AI customer analysis (`POST /api/v1/analyses`, `GET /api/v1/analyses`, `GET /api/v1/analyses/{id}` and `getOpsHold.linked_analysis`): pluggable `bedrock_proxy`, `bedrock` and `openai_compatible` adapters; shared 20-second deadline; at most 3 model requests and 4 tool calls; customer-only `get_customer_context` allowlist; quote/fact citation verification and deterministic Contract 1.2/1.3 finding composition; advisory-locked idempotency, hourly sandbox quotas and global daily `AI_MODEL_REQUEST_RESERVED` reservations; private `_execution` audit isolation without changing physical columns.
- When `AI_PROVIDER` or `EVIDENCE_BUCKET` is not configured, runtime endpoints fail explicitly (`MODEL_UNAVAILABLE` / `STORAGE_UNAVAILABLE`) without fabricating AI verdicts or claiming `evidence_available=true`.

Automated tests verify these behaviors against real PostgreSQL using injected adapters (`InMemoryEvidenceStore`, `ScriptedModel`). The [1 December live UAT](../docs/guardian/results/2026-12-01-live-uat.md) separately records actual Bedrock-proxy Nova analysis, byte-identical DEV S3 image retrieval and permission checks, plus the initial refund-wording defect and distinct retest. These development integrations do not establish hosted Cloud SQL/GCS or HTTPS acceptance. Do not add secrets to shared docs or commit `.env`.

### Risk fixture release preparation

The manifests do not pin source or image. Privately record the verified release SHA or image digest, fixture recipe, batch, creation and expiry times; generate and apply from that same verified release, including retries. Each new workspace has 17 historical transfers and Bình starts with VND 5,000,000. Verify all 30 fresh workspaces against the recipe, using separate smoke workspaces for real payments and original journeys. An already applied batch is verified and preserved on retry; a generated but unapplied manifest uses the fixture code of the executing release. A partially applied old suite can mix recipes when resumed with new code, so verify every workspace and do not assume a manifest pins the seed. Do not reset issued workspaces. The fixed baseline checkpoints expire when the initially 12-day-old observation leaves the 30-day window, just after 18 days; create a fresh batch for later judging.
