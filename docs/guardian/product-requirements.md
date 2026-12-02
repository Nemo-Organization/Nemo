# Guardian product requirements

## Problem and outcome

A customer can authorize a legitimate-looking transfer while being deceived about its purpose. A small payment can be fraudulent. A large unusual payment can be legitimate. Recipient reports can contain useful evidence, duplicated screenshots or unsupported accusations.

Guardian provides recipient warnings, transaction-anomaly warnings and optional image/text evidence verification before money leaves a synthetic wallet. A bounded AI runner interprets evidence and selects server-authorized read-only verification tools. Operators review source-linked findings, supporting and counter-evidence, trace exact references to internal issuance/access records, and separately approve recipient restrictions and targeted notices. See [bounded AI investigation](ai-investigation.md) for tools, limits, UI and source-validation rules.

Success means a judge can change the evidence and observe a correspondingly different decision. The first customer in the main story is protected by a pre-existing, operator-verified recipient restriction. A wholly new recipient and an ordinary transfer can remain undetected when the customer supplies no external context.

## Users and screens

| Role | Screen | Authorized actions |
| --- | --- | --- |
| Customer | Transfer and refund context | See own account, drafts, orders, refunds and notices; assess, confirm or cancel own transfer; analyze an image; submit a report |
| Operator | Reports, evidence and reviews | Read sandbox reports and trace evidence; resolve reports; create/revoke restrictions; approve/reject held transfers; publish batch notices |
| Demo controller | Scenario toolbar | Create a new isolated sandbox, choose a seeded actor, settle a seeded approved refund |

The customer starts with available funds and a transfer form. Opening “Review transfer” shows recipient, amount and any applicable reasons. From this review or the held transfer, the customer can check a message and return to that same transfer. Orders, reports, transaction history and safety notices have their own entry points. Surface a published notice for its recipient on the wallet. Grouping these destinations into tabs is a layout choice. The operator screen contains report and hold queues and a detail drawer/page. The detail view includes source evidence, trace matches, recipient decision and notice preview.

## Functional requirements

| ID | Requirement and acceptance condition |
| --- | --- |
| G01 | A new demo creates an isolated sandbox with actors, accounts and fixtures. A session can only list or mutate records authorized for its actor in its own sandbox. Selecting a demo actor requires the controller credential for that sandbox. |
| G02 | A customer creates a positive-integer VND transfer to another customer's account or an ownerless account in the same sandbox. The backend supplies the recipient identity and excludes the customer's own accounts from the picker. Inaccessible or foreign-sandbox IDs return 404. |
| G03 | Assessment returns independent behavioral and recipient signals. A normal amount to a `HOLD` recipient returns `HOLD`; a large anomaly to a recipient with no restriction returns `WARN`. |
| G04 | The initial behavioral rule uses settled outgoing transfers created within the preceding 30 days, excluding future creation or completion timestamps. With at least five observations, flag an amount at least three times the median AND at least VND 2,000,000. Below five observations return `INSUFFICIENT_HISTORY`. Record the rule version and inputs. This threshold is a contest assumption. |
| G05 | Assessment uses the most severe currently active recipient restriction. A recipient's bank code, account identifier and verified display name are distinct fields. A report count never directly changes the recipient restriction. |
| G06 | Confirm executes current server-side rules. For a warning, require acknowledgement of an unexpired assessment with matching current facts. A stale acknowledgement returns 409 and fresh assessment details. A hold takes precedence over acknowledgement. |
| G07 | A successful transfer atomically debits the sender and credits the synthetic recipient once. The customer owning the credited account can verify the same transfer ID under Received and the credited balance. Receipts contain only settled transfers and masked sender identity. Repeated confirmation returns the existing result. Insufficient available funds returns 409 without an overdraft or partial ledger write. |
| G08 | A hold reserves the amount without posting a debit. Show status, reason, expiry, available funds, cancellation and a support/review state. Cancel/reject/expire releases the reservation once. |
| G09 | Operator clearance changes a held transfer to `READY` and records actor, reason and the exact restriction being overridden. The customer must confirm again. A new or changed recipient restriction invalidates the old clearance. The original hold deadline remains in effect. |
| G10 | A customer submits an image or text to analyze, optionally linked to one owned draft and one owned order. Amount/order/fee facts come from backend records. A missing fee is unknown. A consistent message never certifies a sender as legitimate. |
| G11 | AI interprets evidence and may call get_customer_context for the run's linked owned resources. Return requested action, claimed purpose, quotes, supported references, missing information, a server-gated MISMATCH/CONSISTENT/UNCERTAIN finding and an optional source-linked dossier. Each retained dossier finding cites valid run-local sources. Invalid or missing support must not produce a definitive finding. Persist model status separately from user decisions; timeout preserves official facts and an explicit inconclusive result. |
| G12 | Reporting creates a review item referencing owned evidence. It does not create an active recipient restriction. Reports support `RECEIVED`, `IN_REVIEW`, `RESOLVED`, `DISMISSED`. RECEIVED may move to any of the other states; IN_REVIEW may resolve or dismiss. RESOLVED and DISMISSED are terminal. Repeating the same review is idempotent; a different terminal decision returns 409. |
| G13 | An operator starts a bounded investigation of one report. AI selects read_case, search_related_reports, lookup_reference or get_batch_access_events as permitted, and returns findings, counter-evidence/unresolved points, related reports, recommended checks and sanitized completed activity. Backend validates every report/source/quote and drops unsupported citations with warnings. Similar reports are a review hypothesis, not proof of a common attacker. |
| G14 | Trace exact extracted references against issuance records. Show the reference, batch, issuing partner, access events, candidate customers and limitations. No match and missing codes are supported results. Similar language alone cannot identify a data source. |
| G15 | Operator decisions require evidence IDs, reason, expiry and an action of `WARN` or `HOLD`. Restriction history is retained. Revoke/create writes a new audited decision, not a silent overwrite. A wrong restriction can be revoked. |
| G16 | For a batch supported by trace evidence, show notice recipients before publishing. Publication requires operator approval and creates one notice per affected customer. An unrelated customer receives none. Notices describe a precaution and official next steps, without naming a partner as a proven offender. |
| G17 | A seeded approved refund can settle once through demo controls. Credit proceeds while an outgoing transfer is held. Order fee data and approval fixtures have provenance labels. |
| G18 | Image files, notes, trace records and provider keys have server-side access controls. Treat all prompt/tool-returned text as untrusted. Tool registry and principal are server-owned; every tool re-checks scope. Customer AI cannot read internal batch/access records. AI has no general SQL, shell, money, cancellation, policy-change or notice-publication tool. |
| G19 | The contest suite issues ten independent judge bundles, each with a sandbox for all three scenarios. Each sandbox has six private actor credentials and an explicit expiry. Refresh, login and reapplying the original manifest preserve issued state. |

## Risk presentation

For a draft, assessment only describes what confirmation would do. At ALLOW, use a quiet line such as “No additional warning identified.” At WARN, show the actual reasons and ask the customer to cancel or acknowledge the current warning and continue. At HOLD, explain the verified recipient restriction, the amount that would be reserved and the option to cancel. Label the continuation “Tiếp tục để rà soát”. Message checking is available on all three paths.

After confirmation returns RISK_HELD, show the actual reservation, reason, review status, original deadline and cancellation action. The held amount applies to this transfer; the customer can start another within their remaining available funds. READY keeps the reservation and original deadline. Offer final confirmation or cancellation. Show a payment receipt only for SUCCEEDED.

The wallet emphasizes available funds. When reserved funds are zero, all three figures are available in balance details. When positive, also show the wallet’s total reserved funds and posted balance beside the available figure. Transfer detail identifies the amount held for that specific transfer.

Recipient findings and behavioral reasons remain separate in the response. Localize the applicable reasons with their source; show only relevant information by default. A behavioral warning does not label a merchant fraudulent. The primary video uses a verified `HOLD` recipient; the anomaly branch remains available on the live product.

## Transfer state machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUCCEEDED: Confirm ALLOW or acknowledged WARN
    DRAFT --> RISK_HELD: Confirm current HOLD and reserve
    DRAFT --> CANCELED: Customer cancels
    DRAFT --> EXPIRED: Draft expires
    RISK_HELD --> READY: Operator clears exact restriction
    RISK_HELD --> REJECTED: Operator rejects
    RISK_HELD --> CANCELED: Customer cancels
    RISK_HELD --> EXPIRED: Deadline reached
    READY --> SUCCEEDED: Customer reconfirms and checks pass
    READY --> RISK_HELD: New restriction requires review
    READY --> CANCELED: Customer cancels
    READY --> EXPIRED: Original deadline reached
```

A draft expires after 30 minutes. A first hold creates a 15-minute review deadline. A state becomes expired before any later command is applied when its deadline has passed. Browser countdowns are informational. The server owns time. Background cleanup updates expired reservations, and money-reading/writing endpoints reconcile due holds before returning available funds. Cleanup failures must not let an expired transfer execute or keep a displayed available balance stale.

## Quality requirements

- Monetary operations use database transactions, account locks, unique keys and integer VND. Concurrent retries, expiry, cancellation and confirmation converge to one outcome.
- A transfer's original sender, recipient and amount are immutable. Editing creates a new draft. Confirmation and cancellation are naturally idempotent by transfer ID; terminal conflicts return 409.
- Assessment has a five-minute lifetime and a fingerprint of relevant current facts. Confirmation recomputes facts. Recipient restriction changes can escalate to HOLD immediately.
- AI runs share a 20-second deadline, at most three model requests (including retry/final formatting), four tool executions and one transient retry within both budgets. Count actual provider attempts separately from logical analysis/investigation quotas. Return safe FAILED/TIMED_OUT and UNCERTAIN states on failure or budget exhaustion. Authorization, risk, exact tracing and cancellation work when the model is unavailable.
- Preserve raw evidence with restricted access and validated content type. Limit files to 5 MiB and reject unsupported formats. Never fetch arbitrary URLs from evidence in core scope.
- Session cookies are HttpOnly/Secure in production. Mutations require CSRF verification and an allowed Origin. Never accept role or sandbox ownership from an unverified header.
- Preserve Vietnamese and English locale parity using Nemo's existing i18n workflow. All planning and API identifiers use English. Primary customer demo copy is Vietnamese.
- Measure actual latency in the deployed app. Aim for ordinary transfer operations within two seconds excluding cold starts and provider analysis. Report observed values rather than promising unmeasured production throughput.

## Delivery scope

Core includes two roles/screens, three independent demo scenarios, synthetic wallet transfers/refunds, warnings and bounded holds, image/text analysis, reports, exact-reference tracing, operator recipient decisions, targeted notices, audit and evaluation.

Post-contest extensions include automated many-report clustering beyond the small operator batch, partner suspension, full policy replay, native mobile integrations, external payment settlement, trained behavioral models and live threat feeds. See the expansion document for their dependencies.

## 25 November scope clarification

The AI panels are contextual evidence-check/investigation actions, not a general chatbot. No conversation/message tables, SSE/token streaming, automatic model rotation, trained transaction-anomaly model or real-money wallet is added. The existing amount/median rule remains deterministic. New-user signup, banking account verification and natively reading external chat apps are outside core.

The initial HOLD in MAIN_REFUND comes from an existing reviewed restriction. Do not attribute that hold to AI. Demonstrate additional AI value by changing the evidence while keeping the transaction fixed, including a legitimate purchase and missing-information counterexample. Exact code matching is backend work; model-selected verification and source-supported interpretation require separate evaluation.

Fresh risk demonstrations must support comparison across seeded histories and new assessments after real settlement. The baseline uses eligible settled outgoing transfers created in the preceding 30 days, at least five observations, and a threshold of max(VND 2,000,000, three times the median). Confirmation re-evaluates current facts automatically; there is no manual reassessment action in the UI. See [J-12 risk UAT](uat-guide.md#j-12--hồ-sơ-rủi-ro-theo-lịch-sử-workspace-thử-nghiệm-mới) for exact examples and freshness constraints.
