// Shared AI analysis, model evidence, official facts, and dossier DTOs (OpenAPI v1.4).

export type QuoteSourceDto = "IMAGE_TRANSCRIPTION" | "CUSTOMER_TEXT" | "REPORT";

export type QuoteDto = {
  source: QuoteSourceDto;
  text: string;
  report_id: string | null;
};

export type RequestedActionDto =
  | "PAY_FEE"
  | "PAY_PURCHASE"
  | "CONFIRM_TRANSFER"
  | "SHARE_SECRET"
  | "CONFIRM_LOGIN"
  | "OTHER"
  | "UNKNOWN";

export type AdditionalActionDto = Exclude<RequestedActionDto, "UNKNOWN">;
export type ClaimedTransferDirectionDto = "INCOMING" | "OUTGOING" | "UNKNOWN";

export type ModelEvidenceDto = {
  transcription: string;
  requested_action: RequestedActionDto;
  additional_actions?: AdditionalActionDto[];
  claimed_transfer_direction?: ClaimedTransferDirectionDto;
  claimed_purpose: string;
  quotes: QuoteDto[];
  extracted_references: string[];
  missing_information: string[];
};

export type OfficialFactsDto = {
  transfer_amount_vnd: number | null;
  direction: "OUTGOING" | "UNKNOWN";
  refund_amount_vnd: number | null;
  refund_status: "APPROVED" | "SETTLED" | "UNKNOWN";
  return_fee_vnd: number | null;
  fee_source: string | null;
  order_reference?: string | null;
  order_amount_vnd?: number | null;
};

export type DossierSourceKindDto =
  | "CUSTOMER_TEXT"
  | "IMAGE_TRANSCRIPTION"
  | "TRANSFER"
  | "ORDER"
  | "REFUND"
  | "REPORT"
  | "TRACE_REFERENCE"
  | "ACCESS_EVENT";

export type DossierSourceDto = {
  id: string;
  kind: DossierSourceKindDto;
  resource_id: string | null;
  label: string;
  excerpt: string;
  observed_at: string | null;
};

export type DossierFindingRelationDto =
  | "SUPPORTS_CONCERN"
  | "COUNTERS_CONCERN"
  | "UNRESOLVED";

export type DossierSignalDto =
  | "CLAIMS_OFFICIAL_ROLE"
  | "URGENCY_PRESSURE"
  | "OFF_PLATFORM_CHANNEL"
  | "PAYEE_DIFFERS_FROM_SENDER"
  | "USES_ORDER_DETAILS"
  | "DISCOURAGES_VERIFICATION"
  | "OTHER";

export type DossierFindingDto = {
  id: string;
  statement: string;
  relation: DossierFindingRelationDto;
  source_ids: string[];
  signal?: DossierSignalDto | null;
};

export type DossierActivityToolDto =
  | "get_customer_context"
  | "read_case"
  | "search_related_reports"
  | "lookup_reference"
  | "get_batch_access_events";

export type DossierActivityStatusDto =
  | "SUCCEEDED"
  | "NOT_FOUND"
  | "DENIED"
  | "UNAVAILABLE";

export type DossierActivityDto = {
  step: number;
  tool: DossierActivityToolDto;
  status: DossierActivityStatusDto;
  summary: string;
};

export type InvestigationDossierDto = {
  version: "guardian-dossier-v1";
  sources: DossierSourceDto[];
  findings: DossierFindingDto[];
  activity: DossierActivityDto[];
  recommended_checks: string[];
  limitations: string[];
  citation_warnings: string[];
};

export type AnalysisStatusDto = "PENDING" | "SUCCEEDED" | "FAILED" | "TIMED_OUT";
export type AnalysisFindingDto = "MISMATCH" | "CONSISTENT" | "UNCERTAIN";

export type AnalysisDto = {
  id: string;
  status: AnalysisStatusDto;
  finding: AnalysisFindingDto;
  evidence: ModelEvidenceDto | null;
  official_facts: OfficialFactsDto;
  evidence_available: boolean;
  error_code: string | null;
  replayed: boolean;
  dossier?: InvestigationDossierDto | null;
  created_at?: string | null;
};
