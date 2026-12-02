import type { PaginatedResponse, PaginationParams } from "@/lib/api/client";
import type {
  AccountDto,
  ActorDto,
  AnalysisDto,
  AnalysisFindingDto,
  MeDto,
  NoticeDto,
  OrderDto,
  RecipientDto,
  ReportDto,
  RiskAssessmentDto,
  RiskDecisionDto,
  TransferDirectionDto,
  TransferDto,
  TransferStatusDto,
} from "@/lib/api/types";

export type {
  AccountDto,
  ActorDto,
  AnalysisDto,
  AnalysisFindingDto,
  MeDto,
  NoticeDto,
  OrderDto,
  RecipientDto,
  ReportDto as CustomerReportDto,
  RiskAssessmentDto,
  RiskDecisionDto,
  TransferDirectionDto,
  TransferDto,
  TransferStatusDto,
};

export type AccountBalance = {
  balance: number;
  held: number;
  available: number;
};

export type NoticeKind = "risk" | "refund" | "info";

export type RecipientListDto = PaginatedResponse<RecipientDto>;
export type OrderListDto = PaginatedResponse<OrderDto>;
export type TransferListParams = PaginationParams & {
  direction?: TransferDirectionDto;
};
export type TransferListDto = PaginatedResponse<TransferDto>;
export type AnalysisListDto = PaginatedResponse<AnalysisDto>;
export type CustomerReportListDto = PaginatedResponse<ReportDto>;
export type NoticeListDto = PaginatedResponse<NoticeDto>;

export type CreateTransferRequest = {
  client_request_id: string;
  sender_account_id: string;
  recipient_account_id: string;
  amount_vnd: number;
};

export type ConfirmTransferRequest = {
  acknowledged_assessment_id?: string;
};

export type CreateAnalysisRequest = {
  client_request_id: string;
  transfer_id?: string;
  order_id?: string;
  text?: string;
  image?: File;
};

export type CreateReportRequest = {
  client_request_id: string;
  recipient_account_id: string;
  transfer_id?: string;
  analysis_id?: string;
  narrative: string;
};
