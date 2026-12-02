# Actor transfers and ten judge suites

Approved scope: the user accepted ten independent judge bundles, each containing the three existing scenarios, and requested a plan followed by parallel subagent implementation. Preserve the existing UI style.

## Outcome

A judge can transfer from Linh to another customer or the seeded cafe, log into the receiver in the same scenario/workspace, and verify the same transfer ID and the matching balance increase. Ten bundles contain MAIN_REFUND, FALSE_POSITIVE and INSUFFICIENT_EVIDENCE: thirty independent sandboxes seeded from the same scenario-specific golden fixtures. Refresh/login never reseeds an issued workspace.

## Approach

Reuse the existing CUSTOMER role for a SHOP actor owning the existing CAFE account. Preserve original historical transfers, ledger-derived balances and risk fixtures. Permit other customers' wallets within the same sandbox as recipients, excluding every account owned by the caller. Keep transfer commands, detail, risk, reports and linked AI resources sender-owned. Expose only settled incoming receipts, with masked sender identity, through a direction filter on the existing transfer list. No new merchant subsystem or physical schema migration is needed.

Alternatives considered: exposing a read-only Ops balance dashboard would not allow receiver self-verification; a full merchant role, portal and accounting module would exceed the urgent contest scope. Reusing CUSTOMER preserves authentication and UI conventions.

## Shared API decisions

- GET /transfers accepts direction=OUTGOING|INCOMING, default OUTGOING. Existing callers retain outgoing semantics.
- Transfer gains `sender: Recipient | null = null` and `direction: OUTGOING | INCOMING = OUTGOING`. Projections fill sender with masked account identity. For incoming projections, assessment/review_reason/customer_name/held_at/reviewed_by_name are null, reserved_amount_vnd is zero and direction is INCOMING.
- INCOMING returns only SUCCEEDED transfers into caller-owned accounts. No receiver permission to get/assess/confirm/cancel the sender's transfer, or to link it to private analyses/reports.
- GET /recipients includes ownerless accounts and other CUSTOMER accounts in the same sandbox; excludes all caller-owned accounts.
- SHOP is a CUSTOMER actor named Corner Cafe (synthetic), owning CAFE (existing balance 1,900,000 VND from seven historical credits). Other fixture balances and flows remain unchanged.

## Judge bundles

Add a suite CLI wrapping the existing per-scenario manifest generator/apply operation. Ten bundles use indexes 1..10 in each of three scenario-specific batches; each workspace contains LINH, AN, BINH, MAI, SHOP, OPS. Credentials and IDs differ; business fixtures match within each scenario. Private manifests and credential handouts stay outside Git. Explicit expires-at spans judging and a buffer; existing expiry + 24-hour maintenance cleanup remains. Applying the same manifest is idempotent and never resets balances. Preserve compatibility with previously issued five-actor manifests.

## Acceptance

Normal transfer posts debit/credit once; receiver /me rises by the amount and incoming receipt has the same ID. Actor-to-actor transfers work. Incoming excludes pending/held/failed/canceled records and does not expose private risk/review fields. HOLD/READY do not credit the receiver, cancel/reject/expire release sender reservation, and final reconfirmation credits once. Same actor self-transfer and cross-sandbox access remain denied. All three scenario fixtures and existing AI/privacy boundaries still pass. FE uses existing components/tokens and paired VI/EN translations. Provide concrete before/after UAT checkpoints and a thirty-workspace credential map.

History amount signs represent posted money: positive for settled incoming, negative for settled outgoing, and unsigned for outgoing drafts, holds, READY and unsuccessful terminal states. Persist the selected history direction through refresh and session revalidation without showing a previous actor's financial data while identity is being checked.

## Release

Run backend contract, money/concurrency/auth/fixture/provisioning suites on disposable PostgreSQL; frontend strict i18n, lint, typecheck and build; browser-check sender/receiver with separate profiles. Inspect the configured deployment target and credentials before deploying. Do not expose passwords in logs/source. No deployment success claim without live health and sender/receiver verification.
