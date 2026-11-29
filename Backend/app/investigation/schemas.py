"""Internal schemas for bounded AI investigation, tool execution, and private claim supports.

None of these internal types are serialized wholesale to clients; public responses are projected
through `app.api.schemas` after source and quote validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.api.schemas import (
    ClaimedTransferDirection,
    InvestigationActivity,
    InvestigationSignal,
    InvestigationSource,
    RequestedAction,
    RunStatus,
)
from app.auth.principal import Principal

FactScalar = str | int | bool | None


@dataclass(frozen=True, slots=True)
class ToolSchema:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCallRequest:
    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ModelTurn:
    stop_reason: Literal["tool_use", "end_turn", "max_tokens"]
    tool_calls: list[ToolCallRequest]
    text: str
    structured_output: dict[str, Any] | None
    input_tokens: int
    output_tokens: int
    provider: str
    model: str


class QuoteSupport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["quote"] = "quote"
    source_id: Annotated[str, Field(min_length=1, max_length=80)]
    exact_quote: Annotated[str, Field(min_length=1, max_length=1000)]


class FactSupport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["fact"] = "fact"
    source_id: Annotated[str, Field(min_length=1, max_length=80)]
    field: Annotated[str, Field(min_length=1, max_length=80)]
    value: FactScalar


SupportItem = Annotated[QuoteSupport | FactSupport, Field(discriminator="kind")]


def _coerce_nullish_str(value: Any) -> Any:
    """Coerce model-emitted nullish strings ("null", "none", "") to None without loosening enums."""
    if isinstance(value, str) and value.strip().lower() in {"", "null", "none"}:
        return None
    return value


class FindingProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=80)]
    statement: Annotated[str, Field(min_length=1, max_length=1500)]
    relation: Literal["SUPPORTS_CONCERN", "COUNTERS_CONCERN", "UNRESOLVED"]
    signal: InvestigationSignal | None = None
    supports: Annotated[list[SupportItem], Field(min_length=1, max_length=8)]

    @field_validator("signal", mode="before")
    @classmethod
    def _normalize_nullish_signal(cls, value: Any) -> Any:
        return _coerce_nullish_str(value)


class ModelQuoteInput(BaseModel):
    """Internal quote parser accepting optional `report_id` (always projected strictly later)."""

    model_config = ConfigDict(extra="forbid")

    source: Literal["IMAGE_TRANSCRIPTION", "CUSTOMER_TEXT", "REPORT"]
    text: Annotated[str, Field(min_length=1, max_length=1000)]
    report_id: UUID | None = None

    @field_validator("report_id", mode="before")
    @classmethod
    def _normalize_nullish_report_id(cls, value: Any) -> Any:
        return _coerce_nullish_str(value)


class ModelEvidenceInput(BaseModel):
    """Internal parser for raw model `evidence` JSON before strict public projection."""

    model_config = ConfigDict(extra="forbid")

    transcription: Annotated[str, Field(max_length=12000)] = ""
    requested_action: RequestedAction
    additional_actions: Annotated[list[RequestedAction], Field(max_length=6)] = Field(
        default_factory=list
    )
    claimed_transfer_direction: ClaimedTransferDirection = "UNKNOWN"
    claimed_purpose: Annotated[str, Field(max_length=500)] = ""
    quotes: Annotated[list[ModelQuoteInput], Field(max_length=10)] = Field(default_factory=list)
    extracted_references: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=128)]], Field(max_length=20)
    ] = Field(default_factory=list)
    missing_information: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=500)]], Field(max_length=10)
    ] = Field(default_factory=list)


class CustomerModelOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    evidence: ModelEvidenceInput
    findings: list[FindingProposal] = Field(default_factory=list)
    recommended_checks: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class RelatedReportProposal(BaseModel):
    model_config = ConfigDict(extra="ignore")
    report_id: UUID
    rationale: Annotated[str, Field(min_length=1, max_length=1500)]
    quotes: Annotated[list[ModelQuoteInput], Field(max_length=10)] = Field(default_factory=list)


class OpsModelOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    related_reports: Annotated[list[RelatedReportProposal], Field(max_length=40)]
    missing_information: list[str] = Field(default_factory=list)
    findings: list[FindingProposal] = Field(default_factory=list)
    recommended_checks: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


@dataclass(slots=True)
class SourceRecord:
    source: InvestigationSource
    raw_text: str | None = None
    allowed_facts: dict[str, FactScalar] | None = None


@dataclass(slots=True)
class ToolReceipt:
    call_id: str
    step: int
    tool: str
    status: Literal["SUCCEEDED", "NOT_FOUND", "DENIED", "UNAVAILABLE"]
    summary: str
    payload: dict[str, Any]
    sources: list[SourceRecord] = field(default_factory=list)


@dataclass(slots=True)
class InvestigationContext:
    principal: Principal
    run_id: UUID
    kind: Literal["IMAGE_ANALYSIS", "TEXT_ANALYSIS", "REPORT_GROUPING"]
    linked_transfer_id: UUID | None
    linked_order_id: UUID | None
    customer_text: str | None
    image_bytes: bytes | None
    image_mime: str | None
    deadline_monotonic: float
    ocr_text: str | None = None
    ocr_status: str = "SKIPPED"
    max_model_requests: int = 3
    max_tool_calls: int = 4
    max_output_tokens: int = 1600
    source_catalog: dict[str, SourceRecord] = field(default_factory=dict)
    activity: list[InvestigationActivity] = field(default_factory=list)
    citation_warnings: list[str] = field(default_factory=list)
    total_tool_bytes: int = 0
    output_language: Literal["en", "vi"] | None = None
    root_report_id: UUID | None = None
    report_snapshot: dict[str, Any] = field(default_factory=dict)
    established_batch_ids: set[UUID] = field(default_factory=set)


@dataclass(slots=True)
class InvestigationRunResult:
    status: RunStatus
    parsed_output: CustomerModelOutput | OpsModelOutput | None
    provider: str | None
    model: str | None
    error_code: str | None
    model_requests: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    activity: list[InvestigationActivity]
    sources: dict[str, SourceRecord]
    citation_warnings: list[str]
    validated_result: Any = None
    global_quota_remaining: int | None = None
