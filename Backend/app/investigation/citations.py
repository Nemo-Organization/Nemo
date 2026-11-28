"""Source binding validation, Contract 1.2/1.3 finding composition, and safe dossier projection.

Model proposals are untrusted until every QuoteSupport matches a literal span in a permitted
text/transcription source and every FactSupport equals the canonical typed value in a server-issued
source record. Unsupported proposals are dropped with citation_warnings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.api.schemas import (
    InvestigationDossier,
    InvestigationFinding,
    InvestigationSignal,
    InvestigationSource,
    ModelEvidence,
    OfficialFacts,
    Quote,
    RequestedAction,
)
from app.investigation.references import literal_reference_present
from app.investigation.schemas import (
    CustomerModelOutput,
    FactSupport,
    FindingProposal,
    InvestigationContext,
    ModelQuoteInput,
    QuoteSupport,
    SourceRecord,
)

CUSTOMER_SOURCE_KINDS = frozenset(
    {"CUSTOMER_TEXT", "IMAGE_TRANSCRIPTION", "TRANSFER", "ORDER", "REFUND"}
)
QUOTE_SOURCE_KINDS = frozenset({"CUSTOMER_TEXT", "IMAGE_TRANSCRIPTION", "REPORT"})
ACTION_PRECEDENCE: dict[RequestedAction, int] = {
    "SHARE_SECRET": 0,
    "CONFIRM_LOGIN": 1,
    "PAY_FEE": 2,
    "CONFIRM_TRANSFER": 3,
    "PAY_PURCHASE": 4,
    "OTHER": 5,
    "UNKNOWN": 6,
}
HIGHER_RISK_ACTIONS: frozenset[RequestedAction] = frozenset(
    {"SHARE_SECRET", "CONFIRM_LOGIN", "PAY_FEE", "CONFIRM_TRANSFER"}
)

_WS_RE = re.compile(r"\s+")


def _normalize_ws(text: str) -> str:
    return _WS_RE.sub(" ", text.strip())


def _literal_quote_matches(quote: str, haystack: str | None) -> bool:
    if not quote or not haystack:
        return False
    cleaned_quote = quote.strip()
    if not cleaned_quote:
        return False
    if cleaned_quote in haystack:
        return True
    return _normalize_ws(cleaned_quote) in _normalize_ws(haystack)


def _scalar_equals_typed(actual: object, expected: object) -> bool:
    return type(actual) is type(expected) and actual == expected


def validate_ops_output(output, context):
    """Only observed admitted reports and literal quotes can become related-case links."""
    from app.api.schemas import RelatedReport
    from app.investigation.trace import TRACE_LIMITATIONS

    warnings = list(context.citation_warnings)
    observed = {
        str(r.source.resource_id): r
        for r in context.source_catalog.values()
        if r.source.kind == "REPORT"
    }
    related, seen = [], set()
    for proposal in output.related_reports:
        rid = str(proposal.report_id)
        source = observed.get(rid)
        row = context.report_snapshot.get(rid)
        if (
            row is None
            or source is None
            or proposal.report_id == context.root_report_id
            or rid in seen
        ):
            warnings.append("Dropped an unobserved, duplicate, target or inaccessible report link.")
            continue
        quotes = []
        for quote in proposal.quotes:
            cleaned = quote.text.strip() if quote.text else ""
            if (
                quote.source != "REPORT"
                or quote.report_id != proposal.report_id
                or not cleaned
                or cleaned not in (source.raw_text or "")
            ):
                warnings.append("Dropped an unsupported related-report quotation.")
                continue
            quotes.append(Quote(source="REPORT", text=cleaned, report_id=proposal.report_id))
        if not quotes:
            warnings.append("Dropped a related-report link with no supported quotation.")
            continue
        seen.add(rid)
        related.append(
            RelatedReport(
                report_id=proposal.report_id,
                rationale="Candidate linked for review using the quoted report excerpt; "
                "the relationship and source of disclosure remain unverified.",
                quotes=quotes,
                summary=row["summary"],
                status=row["status"],
            )
        )
    findings, supports = [], []
    for proposal in output.findings[:8]:
        if any(
            isinstance(s, QuoteSupport)
            and (
                s.source_id not in context.source_catalog
                or not s.exact_quote.strip()
                or s.exact_quote.strip() not in (context.source_catalog[s.source_id].raw_text or "")
            )
            for s in proposal.supports
        ):
            warnings.append("Dropped a finding with a nonliteral or unknown quote source.")
            continue
        finding, support = _validate_finding_proposal(
            proposal,
            context,
            CUSTOMER_SOURCE_KINDS | {"REPORT", "TRACE_REFERENCE", "ACCESS_EVENT"},
            warnings,
        )
        if finding is not None:
            kinds = {context.source_catalog[sid].source.kind for sid in finding.source_ids}
            if kinds & {"TRACE_REFERENCE", "ACCESS_EVENT"}:
                finding.statement = (
                    "Recorded system facts establish only "
                    "an investigation scope. Access may be legitimate, and a copied or forwarded "
                    "reference does not prove who disclosed information or establish fault."
                )
                finding.relation = "UNRESOLVED"
                finding.signal = None
            findings.append(finding)
            supports.append(support)
    warnings = list(dict.fromkeys(warnings))[:10]
    limitations = list(TRACE_LIMITATIONS) + [
        s.strip()[:500] for s in output.limitations if s.strip()
    ]
    has_transcription = any(
        s.source.kind == "IMAGE_TRANSCRIPTION" for s in context.source_catalog.values()
    )
    if has_transcription and not any(
        "model-derived" in lim.lower() or "transcription" in lim.lower() for lim in limitations
    ):
        limitations.append(
            "Linked screenshot transcription is model-derived; inspect the original image."
        )
    dossier = InvestigationDossier(
        version="guardian-dossier-v1",
        sources=[s.source for s in context.source_catalog.values()][:40],
        findings=findings,
        activity=context.activity[:4],
        recommended_checks=[s.strip()[:500] for s in output.recommended_checks if s.strip()][:5],
        limitations=limitations[:8],
        citation_warnings=warnings,
    )
    return related[:19], warnings, dossier, supports


@dataclass(frozen=True, slots=True)
class ValidatedCustomerAnalysis:
    finding: Literal["MISMATCH", "CONSISTENT", "UNCERTAIN"]
    evidence: ModelEvidence
    dossier: InvestigationDossier
    validated_supports: list[dict[str, object]]


def register_customer_input_sources(
    context: InvestigationContext, *, transcription: str | None = None
) -> None:
    """Populate run-local input text and model-derived image transcription sources."""
    if context.customer_text and context.customer_text.strip():
        excerpt = context.customer_text.strip()[:1000]
        context.source_catalog["src_customer_text"] = SourceRecord(
            source=InvestigationSource(
                id="src_customer_text",
                kind="CUSTOMER_TEXT",
                resource_id=None,
                label="Submitted customer message text",
                excerpt=excerpt,
                observed_at=None,
            ),
            raw_text=context.customer_text,
        )
    if context.image_bytes is not None and transcription and transcription.strip():
        excerpt = transcription.strip()[:1000]
        context.source_catalog["src_image_transcription"] = SourceRecord(
            source=InvestigationSource(
                id="src_image_transcription",
                kind="IMAGE_TRANSCRIPTION",
                resource_id=None,
                label="Submitted screenshot transcription (model-derived)",
                excerpt=excerpt,
                observed_at=None,
            ),
            raw_text=transcription,
        )


def _normalize_actions(
    primary: RequestedAction,
    additional: list[RequestedAction],
) -> tuple[RequestedAction, list[RequestedAction]]:
    """Enforce Contract 1.2 precedence server-side so misordered actions cannot bypass rules."""
    distinct: list[RequestedAction] = list(dict.fromkeys([primary, *additional]))
    if len(distinct) > 1 and "UNKNOWN" in distinct:
        distinct = [a for a in distinct if a != "UNKNOWN"]
    ordered = sorted(distinct, key=lambda action: ACTION_PRECEDENCE[action])
    return ordered[0], ordered[1:4]


def _validate_evidence_quotes(
    quotes: list[ModelQuoteInput] | list[Quote],
    context: InvestigationContext,
    warnings: list[str],
) -> list[Quote]:
    retained: list[Quote] = []
    for q in quotes:
        if q.source == "CUSTOMER_TEXT":
            src = context.source_catalog.get("src_customer_text")
        elif q.source == "IMAGE_TRANSCRIPTION":
            src = context.source_catalog.get("src_image_transcription")
        else:
            src = None
        if src is None or not _literal_quote_matches(q.text, src.raw_text):
            warnings.append("Dropped an unsupported evidence quote not present in permitted input.")
            continue
        retained.append(Quote(source=q.source, text=q.text.strip(), report_id=None))
    return retained


def _validate_extracted_references(
    refs: list[str],
    context: InvestigationContext,
    warnings: list[str],
) -> list[str]:
    """Retain only references literally present in submitted text or image transcription."""
    permitted_corpus = "\n".join(
        part
        for part in (
            context.customer_text or "",
            (
                context.source_catalog["src_image_transcription"].raw_text or ""
                if "src_image_transcription" in context.source_catalog
                else ""
            ),
        )
        if part
    )
    retained: list[str] = []
    seen: set[str] = set()
    for ref in refs:
        cleaned = ref.strip()
        if not cleaned:
            continue
        if not literal_reference_present(cleaned, permitted_corpus):
            warnings.append("Dropped an extracted reference not found in submitted evidence.")
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            retained.append(cleaned)
    return retained


def _validate_finding_proposal(
    proposal: FindingProposal,
    context: InvestigationContext,
    allowed_kinds: frozenset[str],
    warnings: list[str],
) -> tuple[InvestigationFinding | None, dict[str, object] | None]:
    valid_source_ids: list[str] = []
    has_text_quote = False
    has_payee_fact = False
    verified_supports: list[dict[str, object]] = []

    for support in proposal.supports:
        record = context.source_catalog.get(support.source_id)
        if record is None or record.source.kind not in allowed_kinds:
            warnings.append(f"Dropped finding '{proposal.id}': unknown or unpermitted source_id.")
            return None, None

        if isinstance(support, QuoteSupport):
            if record.source.kind not in QUOTE_SOURCE_KINDS:
                warnings.append(
                    f"Dropped finding '{proposal.id}': quote support targeted non-text source."
                )
                return None, None
            if not _literal_quote_matches(support.exact_quote, record.raw_text):
                warnings.append(
                    f"Dropped finding '{proposal.id}': exact_quote did not match source text."
                )
                return None, None
            has_text_quote = True
            verified_supports.append(
                {
                    "kind": "quote",
                    "source_id": support.source_id,
                    "exact_quote": support.exact_quote.strip(),
                }
            )
        elif isinstance(support, FactSupport):
            facts = record.allowed_facts
            if facts is None or support.field not in facts:
                warnings.append(
                    f"Dropped finding '{proposal.id}': fact field not allowlisted on source."
                )
                return None, None
            if not _scalar_equals_typed(support.value, facts[support.field]):
                warnings.append(
                    f"Dropped finding '{proposal.id}': fact value disagreed with official record."
                )
                return None, None
            if record.source.kind == "TRANSFER" and support.field == "recipient_display_name":
                has_payee_fact = True
            verified_supports.append(
                {
                    "kind": "fact",
                    "source_id": support.source_id,
                    "field": support.field,
                    "value": support.value,
                }
            )

        if support.source_id not in valid_source_ids:
            valid_source_ids.append(support.source_id)

    if not valid_source_ids:
        warnings.append(f"Dropped finding '{proposal.id}': no valid supports remained.")
        return None, None

    if proposal.signal is not None:
        if not has_text_quote:
            warnings.append(
                f"Dropped finding '{proposal.id}': signal requires a literal text quote."
            )
            return None, None
        if proposal.signal == InvestigationSignal.PAYEE_DIFFERS_FROM_SENDER and not has_payee_fact:
            warnings.append(
                f"Dropped finding '{proposal.id}': PAYEE_DIFFERS_FROM_SENDER requires "
                "recipient_display_name FactSupport on TRANSFER."
            )
            return None, None

    public_finding = InvestigationFinding(
        id=proposal.id,
        statement=proposal.statement,
        relation=proposal.relation,
        source_ids=valid_source_ids[:8],
        signal=proposal.signal,
    )
    return public_finding, {"finding_id": proposal.id, "supports": verified_supports}


def compose_customer_finding(
    evidence: ModelEvidence,
    official_facts: OfficialFacts,
    findings: list[InvestigationFinding],
) -> Literal["MISMATCH", "CONSISTENT", "UNCERTAIN"]:
    """Deterministic Contract 1.2 + 1.3 finding composition rules (first matching rule wins)."""
    has_supported_quote = len(evidence.quotes) > 0
    if not has_supported_quote:
        return "UNCERTAIN"

    # Rule 1 (Contract 1.3): message claims INCOMING while linked transfer is OUTGOING.
    if evidence.claimed_transfer_direction == "INCOMING" and official_facts.direction == "OUTGOING":
        return "MISMATCH"

    # Rule 2 (Contract 1.2): PAY_FEE in primary/additional actions + verified zero return fee.
    actions = {evidence.requested_action, *evidence.additional_actions}
    if "PAY_FEE" in actions and official_facts.return_fee_vnd == 0:
        return "MISMATCH"

    # Rule 3 (Contract 1.2): Explicit PAY_PURCHASE with no identified contradiction.
    # Signals never change the composed finding (ai-investigation.md & evaluation.md).
    has_non_signal_concern = any(
        f.relation == "SUPPORTS_CONCERN" and f.signal is None for f in findings
    )
    has_higher_action = any(action in HIGHER_RISK_ACTIONS for action in evidence.additional_actions)
    if (
        evidence.requested_action == "PAY_PURCHASE"
        and not has_higher_action
        and evidence.claimed_transfer_direction != "INCOMING"
        and not has_non_signal_concern
    ):
        return "CONSISTENT"

    # Rule 4: Every other case remains UNCERTAIN.
    return "UNCERTAIN"


def validate_customer_output(
    output: CustomerModelOutput,
    official_facts: OfficialFacts,
    context: InvestigationContext,
) -> ValidatedCustomerAnalysis:
    """Validate model output against permitted sources and compose the customer verdict."""
    warnings = list(context.citation_warnings)
    register_customer_input_sources(context, transcription=output.evidence.transcription)

    valid_quotes = _validate_evidence_quotes(output.evidence.quotes, context, warnings)
    valid_refs = _validate_extracted_references(
        output.evidence.extracted_references, context, warnings
    )
    primary_action, additional_actions = _normalize_actions(
        output.evidence.requested_action, output.evidence.additional_actions
    )
    sanitized_evidence = ModelEvidence(
        transcription=output.evidence.transcription if context.image_bytes is not None else "",
        requested_action=primary_action,
        additional_actions=additional_actions,
        claimed_transfer_direction=output.evidence.claimed_transfer_direction,
        claimed_purpose=output.evidence.claimed_purpose,
        quotes=valid_quotes,
        extracted_references=valid_refs,
        missing_information=output.evidence.missing_information,
    )

    retained_findings: list[InvestigationFinding] = []
    validated_supports: list[dict[str, object]] = []
    for proposal in output.findings[:8]:
        public_finding, bound = _validate_finding_proposal(
            proposal, context, CUSTOMER_SOURCE_KINDS, warnings
        )
        if public_finding is not None and bound is not None:
            retained_findings.append(public_finding)
            validated_supports.append(bound)

    finding = compose_customer_finding(sanitized_evidence, official_facts, retained_findings)
    limitations = [item.strip()[:500] for item in output.limitations if item.strip()][:8]
    if context.image_bytes is not None and not any(
        "model-derived" in lim.lower() or "transcription" in lim.lower() for lim in limitations
    ):
        if len(limitations) < 8:
            limitations.append(
                "Screenshot transcription is model-derived; inspect the original image."
            )

    recommended = [item.strip()[:500] for item in output.recommended_checks if item.strip()][:5]
    dedup_warnings = list(dict.fromkeys(w[:500] for w in warnings if w.strip()))[:10]
    public_sources = [
        record.source
        for record in context.source_catalog.values()
        if record.source.kind in CUSTOMER_SOURCE_KINDS
    ][:40]

    dossier = InvestigationDossier(
        version="guardian-dossier-v1",
        sources=public_sources,
        findings=retained_findings,
        activity=context.activity[:4],
        recommended_checks=recommended,
        limitations=limitations,
        citation_warnings=dedup_warnings,
    )
    return ValidatedCustomerAnalysis(
        finding=finding,
        evidence=sanitized_evidence,
        dossier=dossier,
        validated_supports=validated_supports,
    )


def build_partial_dossier(
    context: InvestigationContext, *, limitation: str
) -> InvestigationDossier:
    """Build a safe partial dossier for FAILED or TIMED_OUT runs with permitted sources/activity."""
    register_customer_input_sources(context)
    allowed = CUSTOMER_SOURCE_KINDS
    if context.principal.role == "OPERATOR" and context.kind == "REPORT_GROUPING":
        allowed = allowed | {"REPORT", "TRACE_REFERENCE", "ACCESS_EVENT"}
    public_sources = [
        record.source for record in context.source_catalog.values() if record.source.kind in allowed
    ][:40]
    dedup_warnings = list(dict.fromkeys(w[:500] for w in context.citation_warnings if w.strip()))[
        :10
    ]
    return InvestigationDossier(
        version="guardian-dossier-v1",
        sources=public_sources,
        findings=[],
        activity=context.activity[:4],
        recommended_checks=[],
        limitations=[limitation[:500]],
        citation_warnings=dedup_warnings,
    )
