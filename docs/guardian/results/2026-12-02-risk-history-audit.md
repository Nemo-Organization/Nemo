# Risk-history audit — 2 December 2026

Baseline: `dev` commit `1ecdacf`, after PR #23. This is a source and disposable PostgreSQL/FastAPI HTTP audit, not evidence about an unspecified hosted revision. User-provided files under `TEST/` were not changed.

## Current behavior

- `Backend/app/risk/facts.py` reads the current sender wallet's SUCCEEDED outgoing history from PostgreSQL, scoped to its sandbox and excluding the current transfer.
- Policy `guardian-rules-v1` requires at least five observations in the 30-day creation-time window. ANOMALOUS requires both amount >= 2,000,000 VND and amount >= three times the median. Confirmation reads current facts again under its account locks.
- The frontend consumes backend decisions/signals. Its localized AMOUNT_ABOVE_BASELINE text is fixed prose; no numeric baseline is returned in the public assessment DTO. It hides the signal boxes on ALLOW. No current VI/EN string says “last three transfers.”

## Existing seed coverage

All three scenario fixtures have the same behavioral profiles:

| Sender | Eligible samples | Median VND | Effective threshold VND |
| --- | ---: | ---: | ---: |
| Linh | 5 | 300,000 | 2,000,000 |
| An | 2 | 200,000 | None: insufficient history |
| Binh | 3 | 135,000 | None: insufficient history |
| Mai | 2 | 100,000 | None: insufficient history |
| Corner Cafe | 0 outgoing | None | None: insufficient history |

The cafe's seven incoming receipts do not establish its outgoing baseline. Consequently Linh is the only fresh seeded actor that can demonstrate behavioral anomalies, and every eligible Linh amount at or above 2 million exceeds both bounds. The demo has no sufficiently high-baseline actor showing a normal payment above that floor.

## Runtime counterproof

Dedicated PostgreSQL 16 container, loopback port 5545, database `guardian_risk_audit_test`; application development/Neon credentials were not used. Existing risk/assessment/transfer/concurrency coverage passed **84 tests in 44.89 seconds**.

Real FastAPI HTTP requests and persisted assessment facts showed:

For this counterproof, the isolated fixture contained six additional 2,000,000 VND settlements aged 35–40 days, with paired ledger entries and sufficient opening funds. The probe moved those existing fixture timestamps into the current window while keeping the target drafts, account balances and recipient restrictions unchanged. This directly tests the history query and confirmation-time recomputation; it is not a claim that six additional payments were entered through the browser. The proposed UAT plan separately requires real new payments for the dynamic demonstration.

| Requested amount | Samples | Median VND | Threshold VND | HTTP result |
| ---: | ---: | ---: | ---: | --- |
| 3,000,000 | 5 | 300,000 | 2,000,000 | 200, WARN / ANOMALOUS / recipient NONE |
| 5,000,000 | 5 | 300,000 | 2,000,000 | 200, WARN / ANOMALOUS / recipient NONE |
| 3,000,000 | 11 | 2,000,000 | 6,000,000 | 200, ALLOW / NORMAL / recipient NONE |
| 5,000,000 | 11 | 2,000,000 | 6,000,000 | 200, ALLOW / NORMAL / recipient NONE |

An unexpired prior warning acknowledgement was rejected with 409 ACKNOWLEDGEMENT_REQUIRED after history changed but still required WARN: ten samples, median 1,250,000 and threshold 3,750,000, with no money write. After reaching eleven samples with median 2,000,000, the same 5,000,000 instruction settled without acknowledgement and had a matched debit/credit. Exactly 6,000,000 still warned at that baseline. Drafts, held and canceled transfers, a failed confirmation with no settlement, incoming/foreign-sandbox transfers and old rows did not affect the eligible snapshot. There is no FAILED transfer state in the application's state machine.

## Timestamp findings

The collector lacks an upper-time bound. An explicitly inserted future-created/future-completed successful row in the isolated fixture was counted, increasing five samples to six. Normal app commands use database time, but bad seed/import timestamps can affect the result. Add a regression and upper bounds before expanding temporal fixtures.

A row created 30 days and 10 minutes ago but completed 29 days, 23 hours and 50 minutes ago was excluded. This matches the current implementation and tests; G04 does not explicitly name the timestamp, so the plan makes the existing creation-time basis explicit. It is not settlement-time recency. A move to completion-time or latest-N history must be a deliberate policy revision.

## Proposed next work

Use the [design](../../superpowers/specs/2026-12-02-risk-history-seed-design.md) and [implementation plan](../../superpowers/plans/2026-12-02-risk-history-seed-review.md): preserve the current policy by default, add a high-baseline Binh profile and genuine post-payment transitions, and expose minimized persisted baseline values in the existing UI. The proposal was not yet implemented at this audit baseline; existing judge sandboxes were not reset. Subsequent work is recorded in [the implementation validation](2026-12-02-risk-history-validation.md).
