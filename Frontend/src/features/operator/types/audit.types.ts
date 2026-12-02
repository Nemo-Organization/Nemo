import type { PaginatedResponse } from "@/lib/api/client";

export type AuditEventDto = {
  id: string;
  actor_id: string | null;
  actor_kind: "CUSTOMER" | "OPERATOR" | "SYSTEM" | "DEMO_CONTROL";
  event_type: string;
  target_type: string;
  target_id: string | null;
  created_at: string;
  summary: string;
};

export type AuditEventListDto = PaginatedResponse<AuditEventDto>;
