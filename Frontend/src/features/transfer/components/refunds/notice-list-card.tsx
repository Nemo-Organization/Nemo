"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import type { SemanticTone } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { NoticeDto, NoticeKind } from "../../types/transfer.types";

const KIND_TONE: Record<NoticeKind, SemanticTone> = {
  risk: "danger",
  refund: "primary",
  info: "muted",
};

function deriveNoticeKind(notice: NoticeDto): NoticeKind {
  const text = `${notice.title} ${notice.body}`.toLowerCase();
  if (
    /(scam|fraud|impersonat|warning|precaution|fee|cảnh báo|lừa đảo|giả mạo|phòng ngừa|thu phí)/.test(
      text,
    )
  ) {
    return "risk";
  }
  if (/(refund|settled|approved|hoàn tiền|tất toán|đã duyệt)/.test(text)) {
    return "refund";
  }
  return "info";
}

export function NoticeListCard({
  notices,
  onMarkRead,
}: {
  notices: NoticeDto[];
  onMarkRead: (noticeId: string) => void;
}) {
  const t = useTranslations("transfer.alerts");
  const formatDateTime = useDateTimeFormatter();

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {notices.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        )}
        {notices.map((item) => {
          const kind = deriveNoticeKind(item);
          const unread = item.read_at === null;
          return (
            <div
              key={item.id}
              className={cn(
                "space-y-2 border p-4 transition-colors",
                unread && "border-primary/40 bg-primary/5",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge tone={KIND_TONE[kind]} className="text-xs">
                    {t(`kind.${kind}`)}
                  </StatusBadge>
                  {unread && (
                    <Badge variant="secondary" className="text-[11px]">
                      {t("unread")}
                    </Badge>
                  )}
                </div>
                <span className="text-xs text-muted-foreground">
                  {formatDateTime(item.created_at)}
                </span>
              </div>
              <p className="text-sm font-medium">{item.title}</p>
              <p className="text-sm leading-relaxed text-muted-foreground">{item.body}</p>
              {unread && (
                <div>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    className="h-7 px-2 text-xs"
                    onClick={() => onMarkRead(item.id)}
                  >
                    {t("markRead")}
                  </Button>
                </div>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
