import { apiClient, type PaginationParams } from "@/lib/api/client";
import type {
  CreateRestrictionRequest,
  RestrictionDto,
  RestrictionListDto,
  RevokeRestrictionRequest,
} from "../types";

export async function listOpsRestrictions(
  params?: PaginationParams & { recipient_account_id?: string },
): Promise<RestrictionListDto> {
  const { data } = await apiClient.get<RestrictionListDto>(
    "/ops/recipient-restrictions",
    { params },
  );
  return data;
}

export async function createOpsRestriction(
  payload: CreateRestrictionRequest,
): Promise<RestrictionDto> {
  const { data } = await apiClient.post<RestrictionDto>(
    "/ops/recipient-restrictions",
    payload,
  );
  return data;
}

export async function revokeOpsRestriction(
  restrictionId: string,
  payload: RevokeRestrictionRequest,
): Promise<RestrictionDto> {
  const { data } = await apiClient.post<RestrictionDto>(
    `/ops/recipient-restrictions/${restrictionId}/revoke`,
    payload,
  );
  return data;
}
