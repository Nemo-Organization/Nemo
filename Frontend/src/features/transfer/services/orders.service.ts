import { apiClient, type PaginationParams } from "@/lib/api/client";
import type {
  NoticeDto,
  NoticeListDto,
  OrderListDto,
} from "../types/transfer.types";

export async function listOrders(
  params?: PaginationParams,
): Promise<OrderListDto> {
  const { data } = await apiClient.get<OrderListDto>("/orders", { params });
  return data;
}

export async function listNotifications(
  params?: PaginationParams,
): Promise<NoticeListDto> {
  const { data } = await apiClient.get<NoticeListDto>("/notifications", { params });
  return data;
}

export async function markNotificationRead(noticeId: string): Promise<NoticeDto> {
  const { data } = await apiClient.post<NoticeDto>(`/notifications/${noticeId}/read`);
  return data;
}
