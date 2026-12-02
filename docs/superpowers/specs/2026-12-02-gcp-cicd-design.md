# GCP CI/CD and independent UAT seeding

Status: user approved the workflow design in chat: PR checks; master releases; a separate manual seed workflow with new batches and same-manifest resume. Implementation must not provision or deploy cloud resources without configured GCP targets.

- PRs to dev/master and pushes run backend/PostgreSQL and frontend checks. Both checks are reusable release gates; no cloud identity on PRs.
- Push to master or manual dispatch on master builds both Dockerfiles from one SHA, pushes to Artifact Registry, deploys/executes an Alembic upgrade-only Cloud Run job, replaces the paired web/API service by immutable digests and checks web, health and judge auth mode. No automatic database reset, downgrade or seeding.
- Cloud SQL PostgreSQL, private evidence storage, Secret Manager versions, identities and WIF are bootstrapped once. Existing service URL supplies the default browser origin; an optional exact HTTPS origin supports a custom domain. GitHub uses short-lived WIF with branch/repository restrictions, never a service-account JSON key.
- Before migration, validate the supported settings inside the built API image without network access. Migration and API startup validate the actual database secret against the configured Cloud SQL socket and database before connecting. The Cloud Run v1 SQL attachment is workload-wide; both containers share the runtime identity, while only API receives database and provider secret environment variables.
- A separate master-only workflow_dispatch accepts action new/resume, batch name and (for new) future offset-aware expiry. It discovers the single 100%-traffic serving revision and its pinned API image. It runs the suite CLI from that image, not an unproven checkout fixture recipe.
- Before apply, persist a single private suite archive and provenance atomically to a private GCS bucket with create-only precondition. Resume downloads the original archive and requires its API digest/source to match the serving release; it never generates replacement credentials. This supports interrupted three-scenario applies without mixing fixture versions.
- Provision through Cloud SQL Auth Proxy on the runner and a separate provisioning database secret; keep credentials in private temporary files/environment, not command arguments, repository, logs or GitHub artifacts. Produce the existing ten handouts and a privately rendered UAT guide with inline account slots. Google Drive is not silently overwritten by CI; the operator publishes the new private guide when issuing a new batch.
- Shared production database concurrency group serializes migration/deploy and seed. No automatic cancellation midway through a database operation. GCP configuration failures stop before cloud mutation.
- Seed failure after archive persistence leaves the archive for resume. Neither automatic deploy nor new seed edits previously issued batch data. Existing CLI duplicate/reapply semantics remain the authority.

## Configuration contract

Common repository/environment variables: GCP_PROJECT_ID, GCP_REGION (asia-southeast1), GCP_SERVICE (guardian), GCP_ARTIFACT_REPOSITORY (guardian), GCP_WORKLOAD_IDENTITY_PROVIDER, GCP_CLOUD_SQL_CONNECTION, optional GCP_DATABASE_NAME (guardian). Auth uses GCP_DEPLOY_SERVICE_ACCOUNT for release and GCP_SEED_SERVICE_ACCOUNT for seed.

Release variables: GCP_RUNTIME_SERVICE_ACCOUNT, GCP_MIGRATION_SERVICE_ACCOUNT, GCP_MIGRATION_DB_SECRET (name:numeric-version), GCP_RUNTIME_DB_SECRET (name:numeric-version), optional GCP_PUBLIC_APP_ORIGIN, GCP_API_ENV_JSON and GCP_API_SECRETS_JSON. JSON maps may only add supported nonsecret AI/storage settings or pinned Secret Manager references. Reserved auth, origin, port and database values cannot be overridden. Secrets are names/versions only, never values.

Seed variables: GCP_PROVISIONING_DB_SECRET (name:numeric-version), GCP_UAT_BUCKET (private archive bucket), optional GCP_SQL_PROXY_IMAGE (official proxy pinned to digest) and GCP_UAT_CONTACT; SEED_ACTION/SEED_BATCH/SEED_EXPIRES_AT from workflow input. The provider/service-account identities and target SQL connection/database are validated before use. Public origin is taken from the serving API literal PUBLIC_APP_ORIGIN; an optional override must match it, and judge auth mode is required.

## Delivery and validation

New branch from latest dev; a separate PR because the previous risk/UAT PR was already merged. Test orchestration guards, exact release rendering, secret/reference validation, immutable archive and resume behavior, source pinning and workflow contracts locally. Run actionlint, frontend checks and existing backend CI; review independently. Actual GCP deployment/seed remains unverified until the project and WIF/bootstrap are configured. Existing Neon UAT and Drive guide remain unchanged by this task.
