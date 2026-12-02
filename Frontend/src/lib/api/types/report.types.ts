import type { ActorDto, RecipientDto } from "./actor.types";

// Shared report and customer notification DTOs (OpenAPI v1.4).

export type ReportStatusDto = "RECEIVED" | "IN_REVIEW" | "RESOLVED" | "DISMISSED";

export type ReportDto = {
  id: string;
  recipient_account_id: string;
  transfer_id: string | null;
  analysis_id: string | null;
  narrative: string;
  status: ReportStatusDto;
  created_at: string;
  resolution_reason: string | null;
  recipient?: RecipientDto | null;
  reporter?: ActorDto | null;
};

export type NoticeDto = {
  id: string;
  title: string;
  body: string;
  created_at: string;
  read_at: string | null;
};
