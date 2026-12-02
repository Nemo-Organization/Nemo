# History-based risk demonstration and seed design

Status: accepted for implementation by the user after auditing `dev` at `1ecdacf`; implemented on `feat/guardian-risk-history-seed`. The existing 30-day policy is retained. Issued workspaces are preserved; hosted provisioning remains an operator step.

## Findings and intended outcome

Current backend policy reads the sender wallet's SUCCEEDED outgoing transfers created in the past 30 days. It requires at least five observations and warns when the amount is at least both 2,000,000 VND and three times the median. The frontend uses API decisions but projects a fixed localized warning and hides the behavior boxes on ALLOW. All three current scenario seeds give only Linh sufficient history, with a 300,000 VND median and a 2,000,000 VND effective threshold.

Judges must be able to compare the same amount across two genuine histories, see the actual sample count/median/threshold, and perform a settled payment that changes the next assessment. Seeded balances, ledger entries and timestamps must explain those results without frontend mock decisions.

## Approach and policy boundary

Accepted approach: retain the documented 30-day median policy, expose a minimized baseline projection, and diversify one existing actor's seed. All eligible settled transfers in that window contribute; the multiplier of three does not mean the last three transactions. A future latest-five policy would require an explicit policy revision and new acceptance.

The current implementation and tests use creation time, not settlement time; G04 itself does not specify that timestamp. Preserve this implementation basis for policy v1 and state it explicitly in G04 during implementation. A separate move to settlement-time recency requires a deliberate policy change. Harden v1 collection against future-created or future-completed rows so bad seed/import timestamps cannot influence today's baseline.

## Seed proposal

Keep all six actors, three scenarios and ten judge bundles. Keep Linh at 10,000,000 VND, An at 4,600,000, Binh and Mai at 5,000,000, and Corner Cafe at 1,900,000. Preserve the original orders, traces, restrictions, notification audience and twelve historical transfers.

Add five settled Binh payments to existing ownerless BOOKSHOP/TRANSIT/PARCEL accounts, with matched debit/credit ledger entries:

| Amount VND | Age at sandbox creation | Baseline use |
| ---: | ---: | --- |
| 1,000,000 | 10 days | Included |
| 1,200,000 | 12 days | Included |
| 1,500,000 | 4 days | Included |
| 4,500,000 | 1 day | Included outlier |
| 3,800,000 | 31 days | Excluded from 30-day baseline |

Binh has seven eligible amounts: 85,000; 135,000; 140,000; 1,000,000; 1,200,000; 1,500,000; 4,500,000. Median is 1,000,000; threshold is 3,000,000. His opening credit becomes 17,360,000 so all eight historical debits still leave 5,000,000. Account creation and opening timestamps must predate the 31-day payment; use an opening age of at least 45 days. No added payment goes to CAFE or NEW_RECIPIENT, preserving the cafe balance and unfamiliar-recipient demo.

At 2,500,000 VND, Linh warns and Binh is normal. Binh's 3,200,000 draft initially warns. After Binh actually pays 1,500,000 through the API, the eligible count is eight, median is 1,100,000 and threshold is 3,300,000. That same draft becomes normal and can settle within the remaining 3,500,000 balance. A separate fresh case adds a real 20,000 payment after that intermediary: count nine, median 1,000,000, threshold 3,000,000; stale ALLOW must then be rechecked as WARN.

## Explainable API and UI

Add optional nullable `behavior_baseline` to RiskAssessment, projected from its persisted facts rather than recalculated in the browser. Its fields are `history_window_days`, `min_observations`, `median_multiplier`, `min_anomaly_vnd`, `sample_count`, `median_vnd` and `threshold_vnd`. Median/threshold must preserve exact half-VND values when applicable; historical rows with unavailable facts project null.

Baseline values are sender-owner-only. The shared assessment serializer also serves Ops queues/details and report-linked transfers; default its new projection to off and opt in only on verified sender-owned customer responses, including assess, outgoing list/detail, confirm/cancel and acknowledgement errors. Incoming receipts and Ops responses retain null baseline metadata. Test these boundaries rather than enabling the field globally.

Use existing UI tokens and paired VI/EN messages. Show baseline details for ALLOW and WARN. Explicitly display insufficient history and its sample requirement rather than presenting it as a normal behavioral assessment. Keep recipient WARN/HOLD independent. “Three times” must describe a multiplier, never the number of recent transactions. Baseline-specific currency formatting must preserve half-VND medians/thresholds; ordinary payment formatting remains unchanged. Never expose raw facts, another actor's history or internal execution data.

User scope amendment: omit the manual “Reassess / Đánh giá lại” action. Keep the baseline snapshot and existing assessment API used when creating a transfer. For the visible WARN-to-ALLOW comparison, cancel the initial draft, settle the intermediary, then create a new draft with the same amount and recipient. For the stale-ALLOW check, keep the draft in one tab while another tab in the same Binh session settles a payment, then confirm the old draft. Confirmation always rechecks current facts; any new warning assessment clears prior acknowledgement by assessment ID. Remove unused frontend reassessment handlers and guards, while preserving server policy and money protections.

## Rollout and acceptance

The current manifests do not pin source code: the executing checkout/image supplies the fixtures. Record the release SHA or image digest, fixture recipe and batch in a private release record, verify that source before provisioning, and issue a fresh judge batch. Applying an old batch must continue preserving its existing state. Do not reset issued workspaces to force the new profile. Recheck all ten bundles and three scenarios against the same recipe, now seventeen historical transfers each. Use separate smoke workspaces and keep all thirty judge workspaces fresh.

The oldest included Binh payment starts twelve days old and leaves the creation-time window just after eighteen elapsed days. Record seed creation time and evaluation time, and keep the stated UAT checkpoints within that freshness interval; use a fresh batch for later sessions rather than silently altering history. The main refund, shop receipt and notification checkpoints must remain unchanged. See the [implementation plan](../plans/2026-12-02-risk-history-seed-review.md) and [audit evidence](../../guardian/results/2026-12-02-risk-history-audit.md).
