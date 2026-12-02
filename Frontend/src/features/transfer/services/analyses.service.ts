import { apiClient, type PaginationParams } from "@/lib/api/client";
import type {
  AnalysisDto,
  AnalysisListDto,
  CreateAnalysisRequest,
} from "../types/transfer.types";

export async function listAnalyses(
  params?: PaginationParams,
): Promise<AnalysisListDto> {
  const { data } = await apiClient.get<AnalysisListDto>("/analyses", { params });
  return data;
}

export async function createAnalysis(
  payload: CreateAnalysisRequest,
  locale: string,
): Promise<AnalysisDto> {
  const form = new FormData();
  form.append("client_request_id", payload.client_request_id);
  if (payload.transfer_id) form.append("transfer_id", payload.transfer_id);
  if (payload.order_id) form.append("order_id", payload.order_id);
  if (payload.text) form.append("text", payload.text);
  if (payload.image) form.append("image", payload.image);

  const { data } = await apiClient.post<AnalysisDto>("/analyses", form, {
    headers: { "Content-Type": "multipart/form-data", "Accept-Language": locale },
  });
  return data;
}

export async function getAnalysis(analysisId: string): Promise<AnalysisDto> {
  const { data } = await apiClient.get<AnalysisDto>(`/analyses/${analysisId}`);
  return data;
}
