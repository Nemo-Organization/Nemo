import type { RecipientDto } from "./actor.types";

// Shared transfer, risk assessment, order, and refund DTOs (OpenAPI v1.4).

export type RefundStatusDto = "APPROVED" | "SETTLED";

export type RefundDto = {
  id: string;
  order_id: string;
  account_id: string;
  amount_vnd: number;
  status: RefundStatusDto;
  settled_at: string | null;
};

export type OrderDto = {
  id: string;
  order_reference: string;
  merchant_name: string;
  original_amount_vnd: number;
  return_fee_vnd: number | null;
  fee_source: string | null;
  fee_verified_at: string | null;
  refund: RefundDto | null;
};

export type RiskReasonCodeDto =
  | "AMOUNT_ABOVE_BASELINE"
  | "RECIPIENT_WARNING"
  | "RECIPIENT_HOLD";

export type RiskReasonDto = {
  code: RiskReasonCodeDto;
  message: string;
  restriction_id: string | null;
};

export type RiskDecisionDto = "ALLOW" | "WARN" | "HOLD";
export type BehaviorSignalDto = "NORMAL" | "ANOMALOUS" | "INSUFFICIENT_HISTORY";
export type RecipientSignalDto = "NONE" | "WARN" | "HOLD";

export type BehaviorBaselineDto = {
  history_window_days: number;
  min_observations: number;
  median_multiplier: number;
  min_anomaly_vnd: number;
  sample_count: number;
  median_vnd: number | null;
  threshold_vnd: number | null;
};

export type RiskAssessmentDto = {
  behavior_baseline?: BehaviorBaselineDto | null;
  id: string;
  transfer_id: string;
  decision: RiskDecisionDto;
  behavior_signal: BehaviorSignalDto;
  recipient_signal: RecipientSignalDto;
  reasons: RiskReasonDto[];
  policy_version: string;
  assessed_at: string;
  expires_at: string;
};

export type TransferStatusDto =
  | "DRAFT"
  | "RISK_HELD"
  | "READY"
  | "SUCCEEDED"
  | "CANCELED"
  | "REJECTED"
  | "EXPIRED";

export type TransferDirectionDto = "OUTGOING" | "INCOMING";

export type TransferDto = {
  id: string;
  sender_account_id: string;
  sender: RecipientDto | null;
  recipient: RecipientDto;
  direction: TransferDirectionDto;
  amount_vnd: number;
  status: TransferStatusDto;
  reserved_amount_vnd: number;
  expires_at: string;
  created_at: string;
  completed_at: string | null;
  assessment: RiskAssessmentDto | null;
  review_reason: string | null;
  replayed: boolean;
  customer_name?: string | null;
  held_at?: string | null;
  reviewed_by_name?: string | null;
};
