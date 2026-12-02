# History-based risk implementation validation — 2 December 2026

Original candidate: commit `11996fa` on `feat/guardian-risk-history-seed`, based on audit commit `9a5c859` after `dev` merge `1ecdacf`. The original verification below includes a manual reassessment button that was subsequently removed at the user's request; see the follow-up section for current scope. No hosted database, Neon data or issued judge workspace was changed. User-owned `TEST/` files were not changed.

## Delivered behavior

The existing `guardian-rules-v1` policy remains: all settled outgoing transfers created within the last 30 days, at least five observations, warning at amount >= max(2,000,000 VND, three times the median). This is a multiplier, not the last three transfers. Future creation and completion timestamps are excluded.

API 1.7.0 adds an optional nullable seven-field baseline snapshot from saved assessment facts. Sender-owned responses expose it; incoming receipts suppress assessments and Ops/report-linked projections retain null baseline metadata. Legacy missing/invalid metadata remains null. There is no physical schema migration; head remains `0002_judge_auth`, with 39 operations across 34 paths.

The existing risk card displays ALLOW/WARN baseline values and explicit insufficient history in VI/EN. Baseline formatting preserves half-VND values. Reassess preserves the instruction and does not post money; a new assessment clears prior acknowledgement. READY warnings can be acknowledged, and reassessment honors only the exact cleared recipient restriction. Late reassessment updates are guarded against a different active object or session.

Fresh fixtures contain seventeen historical transfers, including the five additional Binh payments in the [design](../../superpowers/specs/2026-12-02-risk-history-seed-design.md). His seven eligible observations have median 1,000,000 VND and threshold 3,000,000 VND. Opening chronology is 45 days old; Binh remains at 5,000,000 VND and Corner Cafe at 1,900,000 VND. Existing issued data is preserved on reapply.

## Automated verification

Dedicated PostgreSQL 16 container on loopback port 5545, database `guardian_risk_integration_test`; tests use only an explicit disposable `TEST_DATABASE_URL`.

| Check | Result |
| --- | --- |
| Backend `.venv/Scripts/python.exe -m pytest -q` | **370 passed, 0 failed, 0 skipped**, 364.21 seconds |
| Ruff lint and format check | Passed; 121 files already formatted |
| Strict VI/EN namespace generation | Passed; six namespaces |
| Frontend ESLint and `tsc --noEmit` | Passed |
| `node scripts/test-assessment-state.mjs` | Passed; READY acknowledgement and delayed-state/session replacement guards |
| Fractional formatter assertions | VI `1.000.000,5 ₫`; EN `₫3,000,001.5` |
| Production Next.js build | Passed; 22 pages generated |
| Git whitespace and changed documentation links | Passed |

The PostgreSQL suite covers low/high/sparse histories; inclusive thresholds and half-VND boundaries; future timestamps; sender-only baseline projection; legacy nulls; report/Ops/incoming privacy; actual payments changing the same draft; stale ALLOW returning 409 without settlement; READY clearance/replacement restrictions; receiver balances; refund/notification/trace paths; account-lock concurrency and sandbox isolation. Suite provisioning compares all thirty normalized workspaces and retries after a real settlement to verify preservation of issued state.

The first aggregate attempt in the earlier implementation session encountered two competing-spend tests still using Binh's former amounts while the seed change was being integrated. Their amounts now remain below his new warning threshold while still exceeding his wallet when combined. Both focused cases and the stable 370-test aggregate passed. The prior interrupted process was not used as completion evidence.

Two source reviews covered frontend lifecycle/acknowledgement behavior and integrated backend/seed/privacy behavior. Three findings were addressed: READY acknowledgement, late reassessment replacement, and exact-clearance handling during READY reassessment. The final integrated source review reported no actionable defects.

## Browser and stored-data verification

Production Next.js on `http://localhost:3000`, real same-origin API proxy to FastAPI on port 8080, judge authentication and separate local database `guardian_risk_browser_test`. All actors and payments are synthetic. No mocked risk responses or direct history rewrites were used for the following flow. Fresh disposable credentials remained local and are not release handouts.

| Browser case | Observed outcome |
| --- | --- |
| An → New Contact, 2,500,000 VND | ALLOW with explicit insufficient history: 2 samples, minimum 5, median 200,000, no threshold |
| Linh → New Contact, 2,500,000 VND | WARN: 5 samples, median 300,000, threshold 2,000,000; canceled without settlement |
| Binh → New Contact, 3,200,000 VND | WARN: 7 samples, median 1,000,000, threshold 3,000,000 |
| Same Binh login, second tab pays Home Parcel 1,500,000 VND | Settled; wallet 5,000,000 → 3,500,000 |
| First tab Reassess on the original draft | ALLOW: 8 samples, median 1,100,000, threshold 3,300,000 |
| Second tab pays Home Parcel another 20,000 VND | Settled; wallet 3,500,000 → 3,480,000 |
| First tab confirms its stale ALLOW | HTTP 409; fresh WARN: 9 samples, median 1,000,000, threshold 3,000,000; same draft remains unposted |
| Tick warning acknowledgement, then Reassess | Checkbox clears; confirm becomes disabled until the new warning is acknowledged |
| Linh → Fast Refund Support, 3,200,000 VND, English UI | HOLD reserves 3,200,000; Ops approves READY without sending money. Recent-history confirm returns the fresh WARN and opens its checkbox. Reassess stays WARN with recipient NONE; acknowledging and confirming settles the payment. Linh ends at 6,800,000 with zero reserved |
| Responsive/locale checks | VI warning/baseline/footer inspected at 640px without clipping; English baseline and READY actions verified; viewport override reset |
| Secondary-tab authentication | After reload, secondary tab resolves the current cookie actor and successfully signs out |

Stored assessment rows corroborated draft `fef1b6aa-3a5b-488a-9972-c597da92f1bc` throughout the 7 → 8 → 9 sample sequence. It remained DRAFT with **zero ledger entries**. Both intermediary transfers had matched debit/credit entries of 1,500,000 and 20,000 VND. READY transfer `ad26ee3d-266f-4cf2-88cc-14d0c9eec035` finished SUCCEEDED with exactly a 3,200,000 VND debit and credit. SQL wallet balances matched the visible 3,480,000/6,800,000 values and zero reservations.

The delayed-response guard was checked with executable state assertions and source review, not a network-delayed rendered-browser simulation. The full same-draft WARN → ALLOW settlement and fresh-workspace stale-ALLOW variations are additionally covered by real HTTP acceptance tests. Existing live AI/provider and object-storage UAT evidence remains in the [1 December report](2026-12-01-live-uat.md); those external integrations were not rerun for this deterministic risk change.

## Review and deployment handoff

Review changes against `dev`; use this record, [UAT J-12](../uat-guide.md#j-12--hồ-sơ-rủi-ro-theo-lịch-sử-workspace-thử-nghiệm-mới), [seed deployment notes](../seed-deployment-notes.md) and the [GCP runbook](../cloud-deployment.md). Keep web/API images on the same reviewed revision. No push, merge or cloud deploy is part of this local task.

The operator must record the final provisioning SHA/image digest, fixture recipe, target database, batch and creation/expiry times privately. Generate a fresh ten-bundle suite: three scenarios per bundle, thirty isolated workspaces, six accounts each. Preserve old manifests and issued state; the previously generated v1.6 manifests do not pin the seed source. Use separate smoke workspaces, keep the documented checkpoints within the less-than-eighteen-day freshness interval, and distribute individual handouts privately only after hosted acceptance. Cloud SQL/GCS, HTTPS/Secure cookies and hosted provider/storage checks remain operator release gates.

## Follow-up — manual reassessment removed

At the user's request, removed the manual reassessment buttons for DRAFT/RISK_HELD/READY, their handler, unused session getter/state replacement guard and paired VI/EN action labels. Retained the existing creation-time assessment, baseline display, READY warning acknowledgement and automatic confirmation-time risk checks. Backend, seed data, API contract and provisioning behavior were unchanged.

Updated J-12 and the current requirements/design/plan: compare the initial WARN with a newly created draft after a real payment; use two tabs and confirm the old ALLOW for the stale-assessment case. The manual-button browser results above are historical evidence for `11996fa`, not instructions for the current UI.

After removal, strict namespace generation, ESLint, TypeScript, the remaining acknowledgement regression script and production build all passed; 22 pages were generated. Source verification found no remaining reassessment action props/handler/translation keys or unused replacement/session getter. This follow-up was checked by source and frontend tools; no additional browser or backend run was performed for the removal.

## Dev merge — latest UI retained

Merged `origin/dev` commit `74ec983` (PR #24) into the feature branch in merge commit `912f231`. Resolved three conflicts: the risk assessment card and both transfer locale files. Kept dev's layout, localized decision labels, navigation, held-transfer watcher, history recovery, session handling and confirmation footer. The remaining frontend feature delta spans seven files: baseline rendering/types/formatter, VI/EN copy and the existing acknowledgement helper/check. No manual reassessment action was restored.

On the merged source, the complete PostgreSQL suite passed **370 tests in 335.82 seconds**, with no failures or skips. Strict i18n, ESLint, TypeScript, the acknowledgement check and production build passed; 22 pages were generated. A read-only integration review found no actionable merge defects.

The production browser verified Binh's 2,500,000 VND ALLOW with seven samples, An's explicit two-sample insufficient-history card, and zero manual reassessment buttons. After a real 1,500,000 VND payment, a new 3,200,000 VND draft showed eight samples / median 1,100,000 / threshold 3,300,000. Another tab settled 20,000 VND; confirming the old ALLOW produced a fresh WARN with nine samples / median 1,000,000 / threshold 3,000,000 and an unchecked acknowledgement. This used only synthetic local PostgreSQL data, not the new Neon UAT suite. The narrow-screen screenshot retained the new dev styling and readable baseline card.

The [UAT guide](../uat-guide.md) now follows the current top navigation and provides detailed case steps with paired credential placeholders at each role switch. Actual credentials are rendered only in the user's Drive document from applied private manifests. The guide separates fresh case contexts and explicitly requires judge-mode startup; seeding a database alone does not enable the username/password form. Corner Cafe's sparse-history UI check uses 20,000 VND because its starting 1,900,000 VND balance prevents submitting a 2,500,000 VND instruction through the form.
