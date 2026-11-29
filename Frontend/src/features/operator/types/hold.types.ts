import type { PaginatedResponse } from "@/lib/api/client";
import type { ActorDto, AnalysisDto, TransferDto } from "@/lib/api/types";
import type { RestrictionDto } from "./restriction.types";

export const HOLD_QUEUE_STATUSES = ["RISK_HELD", "READY", "REJECTED"] as const;

export type OpsHoldListDto = PaginatedResponse<TransferDto>;

export type OpsHoldDetailDto = {
  transfer: TransferDto;
  customer: ActorDto;
  linked_analysis: AnalysisDto | null;
  active_restriction: RestrictionDto | null;
  restriction_history: RestrictionDto[];
};

export type ReviewHoldRequest = {
  decision: "APPROVE" | "REJECT";
  reason: string;
};
