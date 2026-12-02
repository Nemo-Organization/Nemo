import { apiClient, type PaginationParams } from "@/lib/api/client";
import type { AuditEventListDto } from "../types";

export async function listOpsAuditEvents(
  params?: PaginationParams,
): Promise<AuditEventListDto> {
  const { data } = await apiClient.get<AuditEventListDto>("/ops/audit-events", {
    params,
  });
  return data;
}
