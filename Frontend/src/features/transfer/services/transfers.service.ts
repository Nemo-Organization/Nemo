import { apiClient, type PaginationParams } from "@/lib/api/client";
import { getMe } from "@/lib/api/session";
import type {
  ConfirmTransferRequest,
  CreateTransferRequest,
  RecipientListDto,
  RiskAssessmentDto,
  TransferDto,
  TransferListDto,
  TransferListParams,
} from "../types/transfer.types";

export { getMe };

export async function listRecipients(
  params?: PaginationParams,
): Promise<RecipientListDto> {
  const { data } = await apiClient.get<RecipientListDto>("/recipients", { params });
  return data;
}

export async function listTransfers(
  params?: TransferListParams,
): Promise<TransferListDto> {
  const { data } = await apiClient.get<TransferListDto>("/transfers", { params });
  return data;
}

export async function getTransfer(transferId: string): Promise<TransferDto> {
  const { data } = await apiClient.get<TransferDto>(`/transfers/${transferId}`);
  return data;
}

export async function createTransfer(
  payload: CreateTransferRequest,
): Promise<TransferDto> {
  const { data } = await apiClient.post<TransferDto>("/transfers", payload);
  return data;
}

export async function assessTransfer(
  transferId: string,
): Promise<RiskAssessmentDto> {
  const { data } = await apiClient.post<RiskAssessmentDto>(
    `/transfers/${transferId}/assess`,
  );
  return data;
}

export async function confirmTransfer(
  transferId: string,
  payload: ConfirmTransferRequest = {},
): Promise<TransferDto> {
  const { data } = await apiClient.post<TransferDto>(
    `/transfers/${transferId}/confirm`,
    payload,
  );
  return data;
}

export async function cancelTransfer(transferId: string): Promise<TransferDto> {
  const { data } = await apiClient.post<TransferDto>(
    `/transfers/${transferId}/cancel`,
  );
  return data;
}
