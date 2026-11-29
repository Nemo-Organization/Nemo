import { apiClient } from "@/lib/api/client";
import type {
  NoticePreviewDto,
  PublishNoticeRequest,
  PublishResultDto,
} from "../types";

export async function previewOpsNotice(
  reportId: string,
  batchId: string,
): Promise<NoticePreviewDto> {
  const { data } = await apiClient.get<NoticePreviewDto>(
    `/ops/reports/${reportId}/notice-preview`,
    { params: { batch_id: batchId } },
  );
  return data;
}

export async function publishOpsNotices(
  reportId: string,
  payload: PublishNoticeRequest,
): Promise<PublishResultDto> {
  const { data } = await apiClient.post<PublishResultDto>(
    `/ops/reports/${reportId}/notices`,
    payload,
  );
  return data;
}
