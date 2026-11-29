import { apiClient, type PaginationParams } from "@/lib/api/client";
import type {
  CreateReportRequest,
  CustomerReportDto,
  CustomerReportListDto,
} from "../types/transfer.types";

export async function createReport(
  payload: CreateReportRequest,
): Promise<CustomerReportDto> {
  const { data } = await apiClient.post<CustomerReportDto>("/reports", payload);
  return data;
}

export async function listOwnReports(
  params?: PaginationParams,
): Promise<CustomerReportListDto> {
  const { data } = await apiClient.get<CustomerReportListDto>("/reports", { params });
  return data;
}
