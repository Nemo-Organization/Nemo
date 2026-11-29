# Guardian Judge Authentication Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` to implement this plan in order. Each task has a test and an acceptance check.

**Goal:** Let each judge sign in with preissued credentials and complete Guardian's Customer and Ops flows against an independent set of seeded data.

**Architecture:** Keep the existing actor cookies, CSRF, roles, sandbox ownership checks and fixture builder. Choose one access mode per deployment. Local development uses the existing demo controller, while the judging deployment uses fixed credentials bound to individual actors. The browser discovers the access mode from the server.

**Tech stack:** FastAPI, SQLAlchemy, PostgreSQL, Alembic, Next.js, React Query and the existing same-origin API proxy.

**Spec:** This plan records the proposed design and its implementation. It builds on [the Guardian scenarios](../../guardian/scenarios.md), [the API contract](../../guardian/openapi.yaml) and [the deployment runbook](../../guardian/cloud-deployment.md).

## Current behavior and impact

The code baseline is `dev` at `680ecc8` plus the current scenario picker, locale changes and expanded fixtures. PR #21 integrated the transfer and operator views. The current sign-in screen supports all three scenarios, lists seeded actors and uses the demo-controller cookie to select one. FE logout clears a browser flag. The actor cookie can still authorize API calls until the server revokes it or it expires.

| Existing behavior | Impact in judging mode |
| --- | --- |
| Sign-in screen and logout | The form takes username and password. Logout revokes the presented server session. |
| Wallet, transfer, assessment, HOLD, cancel and review | Reuse the same routes, DTOs, actor CSRF, role and ownership checks. |
| AI evidence, report, investigation, trace, notice and audit | Use the same logic and data. The Ops account opens the exact report created by the Customer account in its workspace. |
| Switch between Linh, Ops, An and Mai | Sign in as the corresponding actor. Browser profiles can hold the roles in parallel. Provisioning only Linh and Ops would lose the visible notification check for An and Mai. |
| Synthetic refund settlement | The demo controller has an API for settlement. The current FE refund card displays the result. Add an Ops-authorized API for judging mode using the existing ledger guards and keep the existing refund card. |
| Scenario selection and reset | Demo mode keeps the current picker. Judging credentials open an already provisioned workspace. Supply separate credentials for other scenarios and use a spare workspace for a fresh run. |

### UI scope

- Reuse the current `/sign-in` page, `PageContainer`, `Card`, form/input/button components and theme tokens. The login form uses the same spacing and visual hierarchy as the existing sign-in card. Keep the current top bar and make its sign-out click revoke the server session in judge mode.
- In judge mode show username, password, submit and feedback for loading, bad credentials and rate limits. Use paired Vietnamese/English messages, persistent labels, `autocomplete="username"` and `autocomplete="current-password"`. Check keyboard submission, focus on validation errors, small-screen layout and both locales.
- Scope FE edits to auth, session management and route access. Keep the existing Customer and Ops page layouts and component structure. Continue using the current locale navigation, API client, route guards and query keys. Check their behavior using the acceptance matrix below.
- Apply UI UX Pro Max during sign-in implementation once its skill source is available. The skill was requested and its `SKILL.md` was absent from the session's available catalog and local skill locations checked on 30 November. Use the current screen and shared components as the visual reference for this plan.

## Scope and decisions

- Use `GUARDIAN_AUTH_MODE=demo|judge`, default `demo` for checkout compatibility, and explicitly set `judge` on the judging deployment. A missing or invalid mode response stops FE sign-in and offers a retry. The server owns the gate.
- Seed three independent `MAIN_REFUND` workspaces for the minimum number of independent judges and one reserve by default. Each has credentials for Linh, An, Binh, Mai and Ops. Use a separate staging workspace for the video. Provision the two supplemental scenarios through the same command and fixture path. If every judge must try all three, issue a separate workspace and companion credentials for each of the three scenarios per judge.
- Reuse current actor session lifetime and cap it at its sandbox expiry. The judge may sign in again and see the same data. Use an explicit absolute expiry for seeded workspaces beyond the end of Techday, e.g. `2026-12-13T00:00:00+07:00`. Keep the normal 24-hour demo default.
- Additive API release `1.5.0`. Keep all 35 existing route shapes and document which controller routes are disabled in judging mode. New routes make capability and behavior visible in OpenAPI.
- Use fresh disposable PostgreSQL and injected AI/storage for regression work. A deployed smoke test needs separate authorization and a recorded model-request budget. Preserve the existing uncommitted `Frontend/package-lock.json` edit. Keep secrets and credential manifests outside the repo.

## Task 1 · Add persistent credentials, login and server logout

**Files:** `Backend/app/models.py`, new `Backend/migrations/versions/0002_judge_auth.py`, `docs/guardian/schema.sql`, `Backend/app/settings.py`, `Backend/app/auth/dependencies.py`, `Backend/app/auth/service.py`, new `Backend/app/auth/judge.py`, `Backend/app/auth/router.py`, `Backend/app/demo/router.py`, `Backend/app/api/schemas.py`, `Backend/app/main.py`, `docs/guardian/openapi.yaml`, `docs/guardian/CHANGELOG.md`, schema/contract/authorization tests and `.github/workflows/backend-ci.yml`.

- [ ] Add failing PostgreSQL tests in `Backend/tests/test_judge_auth.py` for two workspaces, shared Customer/Ops data within one workspace, cross-workspace access, generic bad credentials, login throttling, old demo cookies, wrong Origin/CSRF and revocation of the raw session token after logout. Keep existing demo auth tests as compatibility coverage.
- [ ] Create `judge_accounts` with unique normalized username, password hash, sandbox ID and composite actor FK. Make the actor binding unique and cascade during sandbox cleanup. Tag judge-issued actor sessions with a nullable judge-account FK and require a matching binding and deployment mode at actor authentication. Old sessions migrate as demo sessions. Keep hardcoded DDL counts and the migration/catalog parity tests synchronized.
- [ ] Add a shared PostgreSQL login limiter with bounded bucket cardinality. Use fixed buckets for deployment-wide admission, existing normalized usernames and a separate bucket for unknown usernames. Check and increment atomically before password verification, reset buckets using DB time and return `429 LOGIN_RATE_LIMITED` with `Retry-After`. Start with 8 attempts/minute for an account and 120/minute globally, then exercise all provisioned judges signing in concurrently. Decode limits and generic errors without echoing input. Document that targeted failed attempts can temporarily throttle a demo account.
- [ ] Implement salted password hashing via a vetted KDF. Use an encoded scrypt hash with a fresh random salt, versioned parameters and constant-time comparison if staying with the standard library. Benchmark the chosen parameters in the final container and bound simultaneous KDF work. Run one comparable verification for an unknown username. Generate strong random passwords in provisioning. Keep submitted passwords out of validation errors, logs, audit and responses.
- [ ] Implement `GET /api/v1/auth/mode` returning a JSON object with `mode` equal to `demo` or `judge`, `POST /api/v1/auth/login` with username and password returning `Me`, and `POST /api/v1/auth/logout` returning `204`. Normalize ASCII usernames to lowercase and cap usernames at 64 characters and passwords at 128 characters. Preserve password whitespace. Login requires approved Origin and selects role and sandbox from the stored account. Issue only `guardian_session`, replace and revoke the presented actor session on success, and clear any lingering `guardian_demo` cookie. Logout requires approved Origin and actor CSRF, revokes only the presented session and expires the cookie using the original path. Login failure returns generic `401 INVALID_CREDENTIALS`.
- [ ] Gate all demo-controller operations in judging mode, including `POST /demo/sessions`, `POST /demo/actors/select` and `POST /demo/refunds/{id}/settle`. Check the server mode even when the request carries a previously valid controller cookie and CSRF from the same database. Prove that authenticating as a Customer cannot reach any Ops write.
- [ ] Validate shared and live OpenAPI, Alembic upgrade from a populated 0001 database, downgrade/upgrade on disposable data, schema parity and the full legacy demo PostgreSQL suite. Keep the old demo journey covering all 35 original operations and add coverage for the three new auth routes here. Task 3 adds the Ops settlement route and completes the contract coverage.

## Task 2 · Provision workspaces and credentials

**Files:** New `Backend/app/provision_judges.py`, `Backend/app/demo/fixtures.py` only if a small reuse change is necessary, new `Backend/tests/test_judge_provisioning.py`, `Backend/README.md` and `docs/guardian/cloud-deployment.md`.

- [ ] Test that provisioning creates distinct sandbox and actor IDs, a complete account per expected actor, an approved refund, initial held-recipient restriction and correct batch membership. Assert the expanded fixtures for all three scenarios, including 12 historical transfers, 7 orders and the additional reports in the two supplemental scenarios. Use the current `seed_sandbox` and match `SHOP-4502` by reference when verifying the unknown fee. Confirm that reapplying the same manifest creates no extra sandbox and conflicting credentials leave existing data intact.
- [ ] Add `python -m app.provision_judges generate --batch <name> --count 4 --scenario MAIN_REFUND --expires-at <offset-ISO8601> --out <private-file>` to generate a private credential manifest, then `python -m app.provision_judges apply --manifest <private-file>` to seed. Generate before DB writes and refuse file overwrite. Document user-only file permissions on Windows and POSIX. Use explicit target credentials from a protected environment and a dedicated provisioning role or the migration role, separate from normal API and janitor connections. Print only counts and safe diagnostics.
- [ ] Seed one workspace and all role bindings in a single transaction. Use deterministic usernames for the manifest and a PostgreSQL transaction lock on the batch while applying to guard concurrent retries. Verify already applied workspaces before treating a retry as success. A new batch name creates fresh workspaces. Preserve data and existing credentials already issued to a judge.
- [ ] Migrate before granting API read access to credentials and the necessary limiter/session writes. Verify the runtime role cannot seed accounts or read the plaintext manifest. Verify the janitor can purge an expired judge sandbox and its credential/session rows under the usual grace period.
- [ ] Rehearse provisioning and expiry in staging. Create final judge sets before submission and reserve staging credentials for team testing and recording. Article 10 requires the submitted product to remain available until Techday and forbids updates after the deadline. Prepare the final baseline before submission. Confirm the organizer's policy before treating an after-submission reseed as permitted.

## Task 3 · Update FE sign-in and preserve the refund journey

**Files:** `Frontend/src/lib/api/session.ts`, `Frontend/src/lib/api/types/actor.types.ts`, `Frontend/src/features/auth/components/sign-in-view.tsx`, `Frontend/src/features/auth/hooks/use-sign-in.ts`, `Frontend/src/hooks/use-session.ts`, `Frontend/src/layouts/app-topbar.tsx`, paired auth locales, `Backend/app/demo/refunds.py`, `Backend/app/operations/router.py`, shared OpenAPI/changelog and PostgreSQL acceptance tests.

- [ ] Keep `/sign-in` and its layout. Render the username/password form in judge mode and the existing actor picker in demo mode. Use the response's role for navigation. Retain the UI for invalid credentials/429 and allow retry. Use `/me` as the source of truth on load, reload and focus in judge mode. Keep demo's local signed-in flag in its own mode.
- [ ] Wire server logout and clear identity-scoped React Query data after successful logout/login or an observed identity change. Cancel outstanding data requests and prevent old results repopulating the new identity. Treat expired-session 401 as signed out. Refresh `/me` before retrying a stale-CSRF action and never automatically replay a money write. Document the same-profile cookie behavior and verify separate profiles work against the same sandbox.
- [ ] Add `POST /api/v1/ops/refunds/{id}/settle` in judging mode. Require Ops, actor Origin/CSRF and the same sandbox. Call the existing settlement logic with the authenticated Ops principal. Preserve refund locking, idempotency and ledger guards. Record Ops attribution for the judge operation and retain DEMO_CONTROL for the legacy route in demo mode.
- [ ] Cover a missing refund, duplicate settlement and a refund from another workspace in API acceptance. Use existing `GET /orders` while signed in as Linh to obtain the seeded refund ID in the test. Assert that Linh's existing Orders/Refunds page reflects the credit after an Ops-authorized settlement. A visible Ops settlement button would be additional UI scope and can be reviewed separately.
- [ ] Run `npm run gen:i18n:strict`, `npm run typecheck`, `npm run lint` and `npm run build` in Frontend. Check auth form, role guards, switching identities, logout, back navigation and expired sessions through the Next proxy. Verify all `Set-Cookie` headers and `Origin` forwarding. The source checkout has a Next rewrite for local development; the private Cloud Run API still needs the service-to-service proxy described in the runbook and an HTTPS smoke test.

## Task 4 · Acceptance and submission sequence

- [ ] Start a migrated disposable PostgreSQL database with a demo-mode and judge-mode backend against the same data. In demo mode rerun the original 35-operation journey. In judge mode use independent browser clients for Linh, Ops, An and Mai in one workspace and a second judge in another workspace.
- [ ] Run normal transfer → held transfer → analyze → cancel → report → Ops investigate/trace → resolve/publish → An sees notice, Mai does not → Ops settles refund → Linh sees the credit exactly once. Assert cross-judge reads/writes are denied and opening another judge's account still displays untouched fixtures. Use an injected model for the automated check.
- [ ] Re-run the whole PostgreSQL suite with zero skips, validate OpenAPI, test DDL parity and run the Frontend build. Verify an upgrade over existing fixtures and exercise logout with a captured old cookie in the disposable test.
- [ ] For an authorized release, migrate staging, serve the app through the real HTTPS proxy and exercise both modes there. Provision the final batch, switch the judge deployment to `judge`, then verify using staging credentials. Supply the product URL and the private delivery method for individual test credentials. Use the same reviewed frontend, backend and deployment settings for the submission.
- [ ] Keep the demo path as the fallback if the judge-mode acceptance flow is not green in time. Use synthetic data in either configuration. Avoid a last-minute mode switch after the submission freeze.

| Flow | Acceptance check |
| --- | --- |
| Login, logout, reload and direct links | From the browser, each credential goes to the correct home, reload restores the same actor and sandbox, logout invalidates the cookie, and a previously visited protected URL requires a fresh login. Try wrong password and expired session in both languages. |
| Existing demo picker | The three scenarios still create the intended seed in demo mode. Selecting an actor in the same sandbox retains its data. Judge mode rejects direct calls to the controller routes. |
| Customer money flows | Normal transfer, warning confirmation, HOLD, cancel, review/READY and reconfirm in the relevant scenario. Confirm balance and reservation totals from the API. |
| Customer evidence and optional Ops investigation | Test text and screenshot analysis, generated prose in the request locale, stable quotations, sending the report, Ops read/trace/review and EN ↔ VI with the same stored run. |
| Restrictions and notices | Create/revoke or review the mistaken hold, check trace scope, publish once, An sees and marks the alert read, Mai does not see it. Verify the second judge's workspace has its initial data. |
| Refund | Ops-only judge API settles the fixture once. Customer's existing refund view shows the updated status and wallet total. |
| Production-style browser connection | Sign in and out through the HTTPS web origin. Verify cookie forwarding, session reload and Origin/CSRF on actual mutations. |

## Review focus

- Old controller and actor cookies must not authorize judge-mode operations.
- Different judge sets must never share fixture rows. All five accounts of one set must share the same workspace.
- A successful logout must invalidate the saved cookie outside the browser as well.
- Login failures and provisioning retries must leave existing judge data intact. Lost or expired sessions can be recovered by signing in again.
- Judge mode must retain the notice audience check and the approved refund credit, and the deployed proxy must pass along cookies.
