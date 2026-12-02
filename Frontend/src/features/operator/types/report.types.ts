import type { PaginatedResponse } from "@/lib/api/client";
import type {
  ActorDto,
  AnalysisDto,
  InvestigationDossierDto,
  QuoteDto,
  RecipientDto,
  ReportDto,
  ReportStatusDto,
  TransferDto,
} from "@/lib/api/types";
import type { RestrictionDto } from "./restriction.types";

export const REPORT_STATUSES = [
  "RECEIVED",
  "IN_REVIEW",
  "RESOLVED",
  "DISMISSED",
] as const;

export type OpsReportListDto = PaginatedResponse<ReportDto>;

export type ReviewReportRequest = {
  status: "IN_REVIEW" | "RESOLVED" | "DISMISSED";
  reason: string;
};

export type TraceReferenceDto = {
  code: string;
  batch_id: string;
  batch_label: string;
  order_id: string;
  partner_id: string;
  partner_name: string;
  issued_at: string;
};

export type AccessEventDto = {
  id: string;
  batch_id: string;
  partner_id: string;
  action: "READ" | "EXPORT";
  occurred_at: string;
  partner_name?: string | null;
  before_report?: boolean | null;
};

export type TraceStatusDto = "MATCHED_SCOPE" | "NO_MATCH" | "NO_REFERENCE";

export type TraceDto = {
  status: TraceStatusDto;
  references: TraceReferenceDto[];
  access_events: AccessEventDto[];
  candidate_customer_count: number;
  limitations: string[];
};

export type RelatedReportDto = {
  report_id: string;
  rationale: string;
  quotes: QuoteDto[];
  summary?: string | null;
  status?: ReportStatusDto | null;
};

export type InvestigateReportRequest = {
  client_request_id: string;
};

export type InvestigationDto = {
  run_id: string;
  status: "PENDING" | "SUCCEEDED" | "FAILED" | "TIMED_OUT";
  related_reports: RelatedReportDto[];
  missing_information: string[];
  citation_warnings: string[];
  dossier?: InvestigationDossierDto | null;
  ran_at?: string | null;
};

export type OpsReportDetailDto = {
  report: ReportDto;
  analysis: AnalysisDto | null;
  trace: TraceDto;
  reporter?: ActorDto | null;
  recipient?: RecipientDto | null;
  linked_transfer?: TransferDto | null;
  linked_order_reference?: string | null;
  active_restriction?: RestrictionDto | null;
  restriction_history?: RestrictionDto[];
  latest_investigation?: InvestigationDto | null;
};
