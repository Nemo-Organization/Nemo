# Guardian GCP deployment runbook

This plan is for team review and operator execution of the judging release, now API v1.7. Hosted resources and acceptance are pending. Neon is development-only. Start hosted judging with a fresh Cloud SQL database and separately provisioned judge accounts. Follow the current [bulk seed deployment notes](seed-deployment-notes.md) for source pinning and the diverse fixture recipe; the [v1.6 handoff](release-1.6.md) is historical context.

For the current automated path, follow the [GCP CI/CD setup and operations guide](../../deploy/gcp/README.md): one-time resource/IAM/WIF bootstrap, exact GitHub `production` variables, master-only release, and an independent immutable `new`/`resume` UAT batch workflow. The build/migrate/deploy examples below remain operator references; do not run them alongside an active production workflow. GCP targets and hosted acceptance remain unverified. Maintenance and Scheduler still require the separate setup in §7, including image updates when maintenance logic or its schema changes.

## 1. Target topology

| Resource | Proposal |
| --- | --- |
| Project and region | Approved billed team project, Singapore (`asia-southeast1`) |
| Cloud Run `guardian` | One second-generation service. Next.js is the HTTPS ingress on port `8080`. Its same-origin `/api/*` rewrite reaches FastAPI on `127.0.0.1:8081` within the same instance. |
| Cloud SQL `guardian-judge` | PostgreSQL 16, database `guardian`, dedicated to judging |
| Cloud Storage | Private regional bucket with uniform bucket-level access and public access prevention |
| Artifact Registry `guardian` | Web and API images built from the same commit and deployed by digest |
| Cloud Run Jobs | `guardian-migrate` and `guardian-maintenance` from the API digest, with separate service identities |
| Cloud Scheduler | `guardian-maintenance-minute`, a dedicated identity invoking the maintenance job |
| Secret Manager | Versioned database URLs, model credentials and, if selected, Cloud Storage HMAC credentials |

See the [design](../superpowers/specs/2026-12-01-gcp-cloudsql-design.md) for the two-service alternative and the [deployment plan](../superpowers/plans/2026-12-01-gcp-cloudsql-deployment.md) for repo preparation. [Cloud Run sidecars](https://docs.cloud.google.com/run/docs/deploying) · [Cloud Storage public access prevention](https://docs.cloud.google.com/storage/docs/public-access-prevention)

## 2. Repository release prerequisites

- Use `Frontend/Dockerfile` and its build-context allowlist. The Docker build defaults to `BACKEND_ORIGIN=http://127.0.0.1:8081` and `NEXT_PUBLIC_API_BASE_URL=/api/v1`. If public absolute links are configured, set `NEXT_PUBLIC_APP_URL` to the final browser origin before building. Accept no secrets through frontend build arguments.
- The current Next rewrite uses a fixed build-time upstream. Verify same-origin cookie issuance, reload, logout, CSRF and Origin checks, multipart upload, error status forwarding, and suitable cache headers on authenticated data and evidence. Check the web image listens on Cloud Run's `PORT`.
- The backend image already packages Alembic, the suite CLI, maintenance and Vietnamese OCR. Test the locked backend suite with PostgreSQL 16 and check head `0002_judge_auth`. The v1.7 application release adds no physical migration. Use [Backend README](../../Backend/README.md) for local validation and [bulk seed deployment notes](seed-deployment-notes.md) for the current suite recipe.
- The current storage adapter supports S3. Validate Cloud Storage XML interoperability against the actual private bucket before accepting it for judging. Test a 5 MiB object with the pinned boto3/botocore stack, including the region used for SigV4, checksum behavior, exact MIME and idempotent delete. If HMAC policy or interop blocks this path, a native GCS `EvidenceStore` using Cloud Run ADC needs implementation and validation. [Next.js rewrites](https://nextjs.org/docs/app/api-reference/config/next-config-js/rewrites) · [Cloud Storage interoperability](https://docs.cloud.google.com/storage/docs/interoperability)

## 3. Runtime settings and secrets

| Consumer | Setting | Release value or source |
| --- | --- | --- |
| Web build | `BACKEND_ORIGIN`, `NEXT_PUBLIC_API_BASE_URL` | `http://127.0.0.1:8081`, `/api/v1` |
| Web runtime | `PORT` | Cloud Run injects `8080` for ingress |
| API | `PORT`, `APP_ENV`, `GUARDIAN_AUTH_MODE`, `PUBLIC_APP_ORIGIN` | `8081`, `production`, `judge`, exact HTTPS browser origin without a path |
| API, migration, maintenance | `DATABASE_URL` | Distinct pinned Secret Manager versions with PostgreSQL role per workload |
| API | `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_CONNECT_TIMEOUT` | `3`, `2`, `10` initially |
| Jobs | `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | `1`, `0` for each single-task execution |
| API, maintenance with XML interop | `EVIDENCE_BUCKET`, `EVIDENCE_S3_ENDPOINT`, `EVIDENCE_S3_REGION` | Private bucket name, `https://storage.googleapis.com`, region verified by the interop probe |
| API, maintenance with XML interop | `EVIDENCE_S3_ACCESS_KEY_ID`, `EVIDENCE_S3_SECRET_ACCESS_KEY` | Separate pinned HMAC credentials for each workload |
| API | `AI_PROVIDER`, `AI_MODEL`, `AI_PROXY_URL`, `AI_API_KEY` | For the implemented `bedrock_proxy` path, use the hosted-tested model, server-only HTTPS proxy URL and pinned proxy credential. See [backend settings](../../Backend/README.md#configuration) for direct Bedrock or OpenAI-compatible options. |
| API | `AI_CUSTOMER_MODEL`, `AI_OPS_MODEL`, `AI_OCR_ENABLED` | Optional tested model overrides, Vietnamese OCR enabled by the API image |
| API | `AI_TIMEOUT_SECONDS`, `AI_MAX_MODEL_REQUESTS`, `AI_OPS_MAX_MODEL_REQUESTS`, `AI_MAX_TOOL_CALLS`, `AI_DAILY_GLOBAL_LIMIT` | Defaults `20`, `3`, `5`, `4`, `300`. Confirm capacity and approved provider quota before judging. |

Inject secrets only into the containers and jobs that need them. Keep role passwords, full URLs, provider secrets and evidence credentials out of build contexts, Git and logs. Record version IDs alongside image digests. [Cloud Run secrets](https://docs.cloud.google.com/run/docs/configuring/services/secrets)

## 4. Provision resources

1. Confirm the GCP project, regional availability and quota, billing and budget, Cloud SQL edition and capacity, and project policy for public Cloud Run ingress, public-IP Cloud SQL and HMAC keys. Enable Cloud Run, Cloud SQL Admin, Artifact Registry, Secret Manager, Cloud Storage and Cloud Scheduler APIs. Enable Cloud Build only if using it.
2. Create or reuse the approved registry and provision Cloud SQL PostgreSQL 16. For a short demo, consider single-zone Enterprise if the team accepts the availability tradeoff. Enable automated backups, point-in-time recovery and deletion protection. Set the maintenance window outside judging and record backup retention.
3. For the default connector path, select public IP with **no authorized networks** and use the Cloud Run Cloud SQL Unix socket. Cloud SQL Auth Proxy authenticates the workload and encrypts the service-to-database hop. When policy requires private IP, configure the approved VPC setup and use Direct VPC egress with private-ranges-only routing as appropriate. Verify access for the service, both jobs and the provisioning host. For direct private PostgreSQL use CA-verified TLS configured for the database endpoint. Estimate the network route separately. Direct VPC egress avoids a dedicated connector’s compute, while subnet usage, transfer and PSC can affect costs. [Cloud SQL connectivity](https://docs.cloud.google.com/sql/docs/postgres/connect-run) · [Private IP options](https://docs.cloud.google.com/sql/docs/postgres/private-ip) · [Direct VPC egress](https://docs.cloud.google.com/run/docs/configuring/vpc-direct-vpc)
4. Create `guardian` and a private evidence bucket. Confirm object soft-delete and retention settings meet cleanup requirements and fit the cost estimate. Configure the tested storage adapter and use synthetic evidence for compatibility checks. [Cloud Storage soft delete](https://docs.cloud.google.com/storage/docs/soft-delete)

## 5. Grant runtime and database access

| Identity | Access |
| --- | --- |
| `guardian-app` service account | `roles/cloudsql.client` for built-in socket access and `roles/secretmanager.secretAccessor` on the required API secrets. The multi-container revision shares the service account. In the automated v1 manifest, the `run.googleapis.com/cloudsql-instances` annotation attaches the socket to the workload; inject pinned database/AI/evidence secret variables only in the API container. |
| `guardian-migrate`, `guardian-maintenance` service accounts | `roles/cloudsql.client` and per-secret `roles/secretmanager.secretAccessor` for their own DB URLs. Maintenance also needs its storage configuration. |
| `guardian-scheduler` service account | `roles/run.invoker` on the maintenance job only |
| Storage principals | API needs object create, get and delete, including failure cleanup. Maintenance needs idempotent object deletion. Scope roles to the bucket. For the XML path, use per-workload service-account HMAC keys. For native GCS, grant the workload service accounts the bucket permissions directly. |
| Deployment operator | Reviewed deployment and registry permissions, `iam.serviceAccounts.actAs` on deployed service accounts, authorized provisioning access and `roles/cloudsql.client` for an operator-hosted Cloud SQL Auth Proxy if selected. |

Create four separate PostgreSQL logins for migration, API, suite provisioning and maintenance. Use SQL or assign explicit custom database roles when creating Cloud SQL users. Built-in users created through the Cloud SQL API without role selection can receive `cloudsqlsuperuser` automatically. The migration role owns application schema objects. Have the DB admin enable `pgcrypto` in `guardian` if the migration role cannot create the extension. Grant the API intended table rights and append-only ledger/audit access. Grant provisioning fixture and account writes. Grant maintenance the reads, updates and purge rights exercised by the maintenance CLI, and validate all roles using their actual credentials. Review future-object grants with each migration. [Cloud SQL PostgreSQL roles](https://docs.cloud.google.com/sql/docs/postgres/users) · [Supported extensions](https://docs.cloud.google.com/sql/docs/postgres/extensions) · [Cloud Storage IAM permissions](https://docs.cloud.google.com/storage/docs/access-control/iam-roles)

For each Cloud Run workload using the built-in socket, store a URL in this format. URI-encode the login and password as needed. `host` is the local socket directory and the managed connector handles transport TLS. The 2nd-generation runtime supports Cloud SQL Auth Proxy v2 for the Cloud SQL server CA options.

```text
postgresql+psycopg://USER:ENCODED_PASSWORD@/guardian?host=/cloudsql/PROJECT:REGION:INSTANCE
```

Check `SHOW max_connections` and `pg_stat_activity` with the actual database sizing. A single API worker can hold `3 + 2 = 5` connections per instance. Start with a maximum of two instances and concurrency 10 per instance, then load-test representative judge traffic. Two overlapping revisions can use about 20 API connections at that configuration before adding scheduled executions, migrations, provisioning, admins and surge headroom. The Cloud Run integration caps connections per instance at 100, and Cloud SQL has its own lower or higher capacity depending on instance settings. Configure alerts and recalculate before changing workers, pools or scaling. [Cloud SQL Cloud Run limits](https://docs.cloud.google.com/sql/docs/postgres/connect-run#connection_limits) · [Cloud Run maximum instances](https://docs.cloud.google.com/run/docs/configuring/max-instances-limits)

## 6. Build, migrate, provision and deploy

The snippets below are Bash templates for the selected socket path. Replace placeholders after approving the target and checking existing resources. The operator runs all cloud commands.

```bash
export PROJECT_ID='TEAM_PROJECT'
export REGION='asia-southeast1'
export INSTANCE_CONNECTION_NAME='TEAM_PROJECT:asia-southeast1:guardian-judge'
export REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/guardian"
export RELEASE_SHA="$(git rev-parse HEAD)"

gcloud auth configure-docker "${REGION}-docker.pkg.dev"
docker buildx build --platform linux/amd64 --push -t "$REGISTRY/api:$RELEASE_SHA" ./Backend
docker buildx build --platform linux/amd64 --push \
  --build-arg BACKEND_ORIGIN=http://127.0.0.1:8081 \
  --build-arg NEXT_PUBLIC_API_BASE_URL=/api/v1 \
  -t "$REGISTRY/web:$RELEASE_SHA" ./Frontend
```

Record both digests. Set `API_IMAGE` and `WEB_IMAGE` to the resulting `IMAGE@sha256:DIGEST` references. Version `1` in the example is a placeholder for the recorded secret version.

```bash
gcloud run jobs deploy guardian-migrate \
  --project="$PROJECT_ID" --region="$REGION" --image="$API_IMAGE" \
  --service-account="guardian-migrate@$PROJECT_ID.iam.gserviceaccount.com" \
  --set-cloudsql-instances="$INSTANCE_CONNECTION_NAME" \
  --set-secrets=DATABASE_URL=guardian-migration-database-url:1 \
  --set-env-vars=APP_ENV=production,DB_POOL_SIZE=1,DB_MAX_OVERFLOW=0 \
  --command=python --args=-m,alembic,upgrade,head \
  --tasks=1 --parallelism=1 --max-retries=0 --task-timeout=300s
gcloud run jobs execute guardian-migrate --project="$PROJECT_ID" --region="$REGION" --wait
```

Confirm a successful job and `SELECT version_num FROM alembic_version` returning `0002_judge_auth`. Take an on-demand backup before any migration on an existing database. Verify schema and role grants, then apply the existing private suite from a protected provisioning host through the approved connector or private path. A local Cloud SQL Auth Proxy can provide a loopback PostgreSQL port using the operator’s authorized Google identity. Use the provisioning DB credential and confirm the destination before running `uv run python -m app.provision_judge_suite apply --suite PRIVATE_SUITE_DIRECTORY` from `Backend/`. A fresh suite creates 30 workspaces and 180 accounts. Preserve the individual handouts and manifests outside Cloud Run images, Git and CI logs. [Judge suite instructions](release-1.6.md#provision-the-judge-suite) · [Cloud SQL Auth Proxy](https://docs.cloud.google.com/sql/docs/postgres/connect-auth-proxy) · [Cloud Run Job deploy options](https://docs.cloud.google.com/sdk/gcloud/reference/run/jobs/deploy)

If running provisioning from the backend image on that host, mount the suite read-only outside `/app` and ensure the container can reach the approved database path. Use `python -m app.provision_judge_suite apply --suite PRIVATE_MOUNT_PATH`.

The current CI/CD workflow renders a Cloud Run v1 service manifest with a second-generation execution environment and the workload-level Cloud SQL annotation described above. For an independent manual deployment using the console or a reviewed v2 manifest:

- Set the service account to `guardian-app`. Set the ingress container `web` to `WEB_IMAGE` and port `8080`. Use `API_IMAGE` for the sidecar `api`, with `PORT=8081` and the API runtime settings. Define a `cloudSqlInstance` volume for the instance and mount it at `/cloudsql` in `api`. Configure API HTTP startup probe `/api/v1/health` at port `8081` and web startup dependency on API. Health verifies process startup. An authenticated read and mutation verify the database.
- Start with one API worker, 60-second request timeout and concurrency/instance limits from §5. Verify the frontend proxy and serving platform permit the actual test payload and the bounded provider latency. Keep scale-to-zero outside the event if accepted. Decide whether to prewarm or keep one minimum instance for judging based on cold-start checks and cost.
- Keep Cloud Run IAM invocation restricted during first deploy if the public origin is unknown. Read the stable URL with `gcloud run services describe guardian --project="$PROJECT_ID" --region="$REGION" --format='value(status.url)'`. Set `PUBLIC_APP_ORIGIN` to that URL or the approved custom HTTPS origin and roll out. Enable approved public Cloud Run invocation for the judge browser, with FastAPI judge authentication and exact Origin/CSRF rules still enforced. Keep any obsolete API service private and ensure it has no traffic path from the browser. [Cloud Run startup order](https://docs.cloud.google.com/run/docs/configuring/services/containers#configure-container-startup-order) · [Cloud Run volume reference](https://docs.cloud.google.com/run/docs/reference/rest/v2/Volume) · [Public Cloud Run access](https://docs.cloud.google.com/run/docs/authenticating/public)

## 7. Expiry and retention job

Deploy `guardian-maintenance` with one container from `API_IMAGE`, its own identity, socket attachment, DB secret and chosen storage settings. Use `python -m app.maintenance`, one task, parallelism one, a bounded task timeout and zero immediate retries during the demo. Set the DB job pool to one. Execute manually with `gcloud run jobs execute guardian-maintenance --project="$PROJECT_ID" --region="$REGION" --wait` and verify the exit status and counters.

Grant the dedicated Scheduler identity `roles/run.invoker` on that job. Schedule an OAuth-authenticated POST every minute at `https://run.googleapis.com/v2/projects/PROJECT_ID/locations/REGION/jobs/guardian-maintenance:run` with JSON body `{}` and the `Asia/Bangkok` time zone. Verify the completed Cloud Run execution, since Scheduler delivery alone shows job launch. Monitor overlapping executions, stale work, failed cleanup and expiration sweep lag. Maintenance retains the sandbox and DB evidence keys when blob deletion fails so subsequent executions can retry. The CLI uses a 24-hour grace window for expired sandboxes. [Execute Cloud Run jobs on a schedule](https://docs.cloud.google.com/run/docs/execute/jobs-on-schedule)

## 8. Hosted acceptance gates

Use a disposable smoke workspace and a separate untouched judge workspace. Record timestamp, revision, check, result, and request ID where available.

1. From the stable public origin, `GET /api/v1/health` returns `{"status":"ok"}` and `GET /api/v1/auth/mode` reports `judge`. Verify an anonymous protected request fails, no standalone API ingress exists, the judge sign-in requires its credentials, and demo-control endpoints deny access in judge mode.
2. Log in and reload. Validate Secure, HttpOnly and SameSite=Lax session cookies. Test valid and missing or invalid CSRF, wrong Origin, logout, and revoked sessions. Verify hosted responses preserve status and cookie updates without shared caching of user data.
3. Complete the 20,000 VND transfer and receipt acceptance from the [release handoff](release-1.6.md#hosted-acceptance-before-distribution), including persistence and fresh workspace isolation. Review PostgreSQL concurrency checks and load-test parallel judge requests within the deployed connection budget.
4. Run J-03 and J-04 with a real provider and synthetic Vietnamese screenshot. Verify an actual Customer analysis, authorized evidence fetch, cross-workspace denial, and Ops investigation and notification. Check the configured model, OCR outcome, expiry, and any timeout/rate-limit signals. [Judge UAT](uat-guide.md#j-03--đối-chiếu-tin-nhắnảnh-và-gửi-báo-cáo)
5. Confirm maintenance succeeds over multiple scheduled executions. With disposable data, verify transfer and stale AI-run reconciliation, expired-sandbox access denial, and scheduled object and row removal after the grace period. Confirm the database recovery point and the rollback revision. Release the judge URL and private per-judge handouts only after these checks pass.

## 9. Cost, monitoring and recovery

- Estimate actual project cost before provisioning using current regional rates. Include Cloud SQL compute, storage, backup/retention, HA if needed, two Cloud Run containers per instance, per-minute Job executions, warm instances, Artifact Registry, Scheduler, Secret Manager, Storage operations and retention, network, and provider billing. Record the stop/retention date, owner and expected residual charges. Set billing alerts and verify credit eligibility with the project owner. [Cloud SQL pricing](https://cloud.google.com/sql/pricing?hl=en) · [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Cloud Storage pricing](https://cloud.google.com/storage/pricing)
- Watch Cloud Run and provider error rates, latency and AI capacity, Cloud SQL connections and storage, and maintenance completion. Use request IDs to correlate failures. Avoid emitting actor credentials, request bodies, private model output or evidence.
- Before promoting, record the stable URL, tested compatible prior Cloud Run revision, both release digests, migration head, job config/digest, bucket and secret version IDs, and backup/PITR recovery point. Roll back app traffic to the compatible revision with `gcloud run services update-traffic guardian --project="$PROJECT_ID" --region="$REGION" --to-revisions="PREVIOUS_REVISION=100"`. Restore the prior maintenance configuration if changed. Re-run hosted acceptance. Keep prior secrets valid through the rollback window.
- App rollback keeps current data. For a faulty schema or data release with no compatible revision, pause writes and maintenance with the operator, restore Cloud SQL into a reviewed recovery target, reconcile evidence objects and lost writes, then reconfigure after validation. Preserve a record of both recovery states. After the demo, pause the schedule and retire judging resources according to the approved retention and recovery window. [Cloud Run rollback](https://docs.cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration) · [Cloud SQL PITR](https://docs.cloud.google.com/sql/docs/postgres/backup-recovery/pitr)
