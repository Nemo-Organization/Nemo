import type { PaginatedResponse } from "@/lib/api/client";

export type RestrictionActionDto = "WARN" | "HOLD";
export type RestrictionStatusDto = "ACTIVE" | "REVOKED" | "EXPIRED";

export type RestrictionDto = {
  id: string;
  recipient_account_id: string;
  action: RestrictionActionDto;
  status: RestrictionStatusDto;
  reason: string;
  evidence_report_ids: string[];
  created_at: string;
  expires_at: string;
  created_by: string;
  revocation_reason: string | null;
  created_by_name?: string | null;
  revoked_at?: string | null;
  revoked_by?: string | null;
  revoked_by_name?: string | null;
};

export type RestrictionListDto = PaginatedResponse<RestrictionDto>;

export type CreateRestrictionRequest = {
  recipient_account_id: string;
  action: RestrictionActionDto;
  reason: string;
  evidence_report_ids: string[];
  expires_at: string;
};

export type RevokeRestrictionRequest = {
  reason: string;
};
