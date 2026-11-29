import { apiClient, type PaginationParams } from "@/lib/api/client";
import type {
  OpsHoldDetailDto,
  OpsHoldListDto,
  OpsHoldTransferDto,
  ReviewHoldRequest,
} from "../types";

export async function listOpsHolds(
  params?: PaginationParams,
): Promise<OpsHoldListDto> {
  const { data } = await apiClient.get<OpsHoldListDto>("/ops/holds", { params });
  return data;
}

export async function getOpsHold(transferId: string): Promise<OpsHoldDetailDto> {
  const { data } = await apiClient.get<OpsHoldDetailDto>(
    `/ops/holds/${transferId}`,
  );
  return data;
}

export async function reviewOpsHold(
  transferId: string,
  payload: ReviewHoldRequest,
): Promise<OpsHoldTransferDto> {
  const { data } = await apiClient.post<OpsHoldTransferDto>(
    `/ops/transfers/${transferId}/review`,
    payload,
  );
  return data;
}
