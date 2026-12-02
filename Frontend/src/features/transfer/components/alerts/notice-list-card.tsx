"use client";

import { useTranslations } from "next-intl";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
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
  info: "info",
};

const UNREAD_SURFACE: Record<NoticeKind, string> = {
  risk: "border-destructive/40 border-l-4 border-l-destructive bg-destructive/6 dark:border-destructive/45 dark:bg-destructive/10",
  refund:
    "border-emerald-600/35 border-l-4 border-l-emerald-500 bg-emerald-500/8 dark:border-emerald-400/35 dark:bg-emerald-500/10",
  info: "border-brand-sky/60 border-l-4 border-l-brand-sky bg-brand-sky/12 dark:border-brand-sky/45 dark:bg-brand-sky/14",
};

function deriveNoticeKind(notice: NoticeDto): NoticeKind {
  const text = `${notice.title} ${notice.body}`.toLowerCase();
  if (
    /(scam|fraud|impersonat|warning|precaution|safety|fee|cảnh báo|lừa đảo|giả mạo|phòng ngừa|lưu ý an toàn|bảo mật|thu phí)/.test(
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
  page,
  totalPages,
  isFetching = false,
  onPageChange,
  onMarkRead,
}: {
  notices: NoticeDto[];
  page: number;
  totalPages: number;
  isFetching?: boolean;
  onPageChange: (page: number) => void;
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
      <CardContent className={cn("space-y-3", isFetching && "opacity-70 transition-opacity")}>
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
                unread ? UNREAD_SURFACE[kind] : "border-border bg-card",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge tone={KIND_TONE[kind]} className="text-xs">
                    {t(`kind.${kind}`)}
                  </StatusBadge>
                  {unread && (
                    <Badge
                      variant="outline"
                      className="border-brand-navy/15 bg-brand-yellow text-[11px] font-semibold text-brand-navy"
                    >
                      {t("unread")}
                    </Badge>
                  )}
                </div>
                <span className="text-xs text-muted-foreground">
                  {formatDateTime(item.created_at)}
                </span>
              </div>
              <p className="text-sm font-medium [overflow-wrap:anywhere]">{item.title}</p>
              <p className="text-sm leading-relaxed text-muted-foreground [overflow-wrap:anywhere]">
                {item.body}
              </p>
              {unread && (
                <div className="pt-1">
                  <Button
                    type="button"
                    size="xs"
                    variant="outline"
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
      {totalPages > 1 && (
        <CardFooter>
          <CustomPagination
            page={page}
            totalPages={totalPages}
            disabled={isFetching}
            onPageChange={onPageChange}
          />
        </CardFooter>
      )}
    </Card>
  );
}
