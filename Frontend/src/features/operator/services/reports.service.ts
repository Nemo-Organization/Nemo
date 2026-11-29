import { apiClient, type PaginationParams } from "@/lib/api/client";
import type {
  InvestigateReportRequest,
  InvestigationDto,
  OpsReportDetailDto,
  OpsReportDto,
  OpsReportListDto,
  ReviewReportRequest,
  TraceDto,
} from "../types";

export async function listOpsReports(
  params?: PaginationParams,
): Promise<OpsReportListDto> {
  const { data } = await apiClient.get<OpsReportListDto>("/ops/reports", { params });
  return data;
}

export async function getOpsReport(reportId: string): Promise<OpsReportDetailDto> {
  const { data } = await apiClient.get<OpsReportDetailDto>(
    `/ops/reports/${reportId}`,
  );
  return data;
}

export async function reviewOpsReport(
  reportId: string,
  payload: ReviewReportRequest,
): Promise<OpsReportDto> {
  const { data } = await apiClient.patch<OpsReportDto>(
    `/ops/reports/${reportId}`,
    payload,
  );
  return data;
}

export async function investigateOpsReport(
  reportId: string,
  payload: InvestigateReportRequest,
  locale: string,
): Promise<InvestigationDto> {
  const { data } = await apiClient.post<InvestigationDto>(
    `/ops/reports/${reportId}/investigate`,
    payload,
    { headers: { "Accept-Language": locale } },
  );
  return data;
}

export async function traceOpsReport(reportId: string): Promise<TraceDto> {
  const { data } = await apiClient.get<TraceDto>(`/ops/reports/${reportId}/trace`);
  return data;
}
