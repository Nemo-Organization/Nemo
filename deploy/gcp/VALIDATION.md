# CI/CD validation — 2 December 2026

This record covers the deployment automation, not a hosted GCP acceptance run.

## Local checks

- 30 orchestration regressions pass: 9 release tests and 21 seed tests.
- Release regressions execute the generated target guards and actual backend Settings validation. Wrong SQL instance/database, unexpected connection options and invalid setting ranges stop before the relevant workload runs; failed preflight/migration never replaces the service.
- Seed regressions cover private bucket checks, create-only archive before apply, interrupted apply/resume, original credential checksums, serving source/digest/origin checks, safe extraction, SQL URL rewriting and child-output suppression. The current guide renders all 51 inline username/password pairs.
- Ruff lint and formatting pass for deployment scripts/tests. Actionlint 1.7.12 passes for every workflow. Local Windows actionlint omits ShellCheck/Pyflakes; the Ubuntu Deployment checks job runs available default analyzers.
- Frontend checks passed in a separate locked install: strict locale generation, lint, typecheck, assessment acknowledgement regression and production build. The current local UAT servers were preserved.
- The release HTTP smoke was checked against the running local production frontend and judge API. Its sign-in probe checks the server-rendered shell; the judge form mounts only after browser-side auth-mode fetching. Hosted browser acceptance remains separate.
- Independent source review found two issues (settings validation before migration and serving-origin selection); both were fixed and re-reviewed with no remaining concrete blockers.

PR checks are the source of truth for Linux/PostgreSQL backend tests, migrations, Docker health/OCR smoke and the frontend production build. See the pull request checks; this file does not claim a remote run occurred before submission.

## Not executed

No GCP project, WIF identity, database role/secret, bucket or hosted URL was supplied for execution. Cloud authentication/IAM, Cloud SQL connectivity/grants, real migrations, release routing, provider/evidence integration, maintenance and hosted UAT require operator validation after [bootstrap](README.md). No GCP resources were deployed and no current Neon UAT batch or Drive guide was changed.
