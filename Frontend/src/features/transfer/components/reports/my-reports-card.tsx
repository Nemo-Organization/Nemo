"use client";

import { useTranslations } from "next-intl";
import { AnimatePresence, m } from "motion/react";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import { listItemMotion } from "@/lib/ui/motion";
import { REPORT_STATUS_TONE } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { CustomerReportDto, RecipientDto } from "../../types/transfer.types";

export function MyReportsCard({
  reports,
  recipients,
  page,
  totalPages,
  isFetching = false,
  onPageChange,
}: {
  reports: CustomerReportDto[];
  recipients: RecipientDto[];
  page: number;
  totalPages: number;
  isFetching?: boolean;
  onPageChange: (page: number) => void;
}) {
  const t = useTranslations("transfer.reports");
  const formatDateTime = useDateTimeFormatter();
  const recipientMap = new Map(recipients.map((r) => [r.id, r]));

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("listTitle")}</CardTitle>
        <CardDescription>{t("listDescription")}</CardDescription>
      </CardHeader>
      <CardContent className={cn("space-y-3", isFetching && "opacity-70 transition-opacity")}>
        {reports.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        )}
        <AnimatePresence initial={false}>
          {reports.map((item) => {
            const recipientName =
              item.recipient?.display_name ??
              recipientMap.get(item.recipient_account_id)?.display_name ??
              shortId(item.recipient_account_id);
            return (
              <m.div
                key={item.id}
                layout
                {...listItemMotion}
                className="space-y-2 border p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold">
                    {shortId(item.id)}
                  </span>
                  <StatusBadge tone={REPORT_STATUS_TONE[item.status]}>
                    {t(`status.${item.status}`)}
                  </StatusBadge>
                </div>
                <p className="text-sm font-medium [overflow-wrap:anywhere]">{recipientName}</p>
                <p className="text-xs leading-relaxed text-muted-foreground [overflow-wrap:anywhere]">
                  {item.narrative}
                </p>
                {item.resolution_reason && (
                  <p className="text-xs text-foreground [overflow-wrap:anywhere]">
                    {t("resolutionReason", { reason: item.resolution_reason })}
                  </p>
                )}
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                  <span>{formatDateTime(item.created_at)}</span>
                  {item.analysis_id && (
                    <Badge variant="outline" className="font-mono text-[11px]">
                      {shortId(item.analysis_id)}
                    </Badge>
                  )}
                </div>
              </m.div>
            );
          })}
        </AnimatePresence>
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
