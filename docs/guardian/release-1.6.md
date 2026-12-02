# Guardian v1.6 deployment handoff

The release adds actor-to-actor transfers, a sign-in for Corner Cafe, settled incoming receipts and ten three-scenario judge bundles. The user will deploy this build. Local validation does not establish hosted release readiness; record the final URL and hosted smoke results before distributing credentials.

## Application configuration

| Component | Setting | Release value |
| --- | --- | --- |
| Backend | `APP_ENV` | `production` |
| Backend | `GUARDIAN_AUTH_MODE` | `judge` |
| Backend | `PUBLIC_APP_ORIGIN` | Exact public frontend origin, including scheme; no route path |
| Backend | `DATABASE_URL` | Dedicated Cloud SQL PostgreSQL runtime credential, with the approved Cloud Run connection path |
| Frontend build | `BACKEND_ORIGIN` | `http://127.0.0.1:8081` for the proposed paired-container Cloud Run revision |
| Frontend build | `NEXT_PUBLIC_API_BASE_URL` | `/api/v1` |
| Frontend build | `NEXT_PUBLIC_APP_URL` | Public frontend origin |

Set `BACKEND_ORIGIN` before `npm run build`: `next.config.ts` generates the `/api/*` rewrites during the build. Browser requests use the frontend origin. Preserve cookies, Origin, CSRF headers and upstream error responses through the hosting proxy. Judging uses Cloud SQL and a private GCS bucket; Neon and the already-tested S3 endpoint are development-only. Follow the [GCP plan's storage gate](cloud-deployment.md#2-repository-release-prerequisites) to verify GCS interoperability or implement and validate the native adapter before enabling hosted evidence. Configure and test the real provider separately on the hosted revision.

## Build and migration

From `Backend/`, install the locked dependencies with `uv sync --locked`. Apply `uv run alembic upgrade head` to the intended database using the migration credential. This change adds no physical schema migration; head remains `0002_judge_auth`. Deploy the v1.6 backend and frontend together.

From `Frontend/`, use `npm ci`, then run:

```text
npm run gen:i18n:strict
npm run lint
npm run typecheck
npm run build
```

## Provision the judge suite

For the planned history-diversity release, follow [the bulk seed preparation notes](seed-deployment-notes.md) and its release-pinning and smoke-workspace checks. This v1.6 handoff describes the earlier fixture recipe; do not assume an already issued suite has the new Bình history.

The prepared private suite contains `suite.json`, `refund.json`, `correction.json`, `evidence.json` and ten `judge-01.json` through `judge-10.json` handouts. Keep the original directory intact. With the target provisioning database credential configured, run from `Backend/`:

```text
uv run python -m app.provision_judge_suite apply --suite <private-suite-directory>
```

The suite validates handouts against all three manifests before applying data. A fresh target reports 30 workspaces created. Reapplying the same suite verifies existing accounts and preserves balances and state; it does not reset tests. If deployment needs a different expiry or a fresh run, generate a new suite with a new batch name and private output directory as described in [Judge provisioning](../../Backend/README.md#judge-provisioning).

Each handout has 18 credential pairs: six actors in each of the three independent scenarios. Send a judge only the handout for their bundle, the public URL and the [UAT guide](uat-guide.md). Keep scenario manifests and the suite index with the deployment operator.

## Hosted acceptance before distribution

1. Through the public frontend URL, `/api/v1/health` returns `ok` and `/api/v1/auth/mode` returns `judge`. The sign-in page shows issued credentials, without the demo actor picker.
2. Create a separate single-scenario smoke batch using `app.provision_judges generate --count 1` and `apply` with a new batch name and private manifest. Keep all ten judge bundles fresh. In the smoke workspace, Linh starts at 10,000,000 VND and Corner Cafe at 1,900,000 VND. Send 20,000 VND, then sign into the cafe in the same workspace. Linh is 9,980,000; cafe is 1,920,000. Sent and Received show the same full transfer ID. Reload preserves the result.
3. Verify a judge bundle remains at its original balances and cannot see the smoke transfer. Do not distribute the used smoke credentials as a fresh judge bundle.
4. Follow J-03/J-04 for the live provider and evidence/notification flow. Local injected-provider tests do not replace this environment-specific check.
5. Confirm the issued expiry covers judging and its buffer. Sessions can expire before the workspace; logging in again resumes the same data. Workspace expiry blocks access, and maintenance can purge its data after an additional 24-hour grace period.

See the [validation record](validation.md) for the actual local commands and outcomes.
