import type { ActorDto } from "@/lib/api/types";

export type NoticeRecipientOrderDto = {
  actor_id: string;
  order_reference: string;
};

export type NoticePreviewDto = {
  batch_id: string;
  source_report_id: string;
  recipients: ActorDto[];
  count: number;
  batch_label?: string | null;
  suggested_title?: string | null;
  suggested_body?: string | null;
  already_published?: boolean | null;
  recipient_orders?: NoticeRecipientOrderDto[];
};

export type PublishNoticeRequest = {
  batch_id: string;
  title: string;
  body: string;
};

export type PublishResultDto = {
  batch_id: string;
  source_report_id: string;
  recipient_count: number;
  created_count: number;
};
