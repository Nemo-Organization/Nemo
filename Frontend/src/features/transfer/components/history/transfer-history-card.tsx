"use client";

import { useLocale, useTranslations } from "next-intl";
import { CopySimpleIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";
import { toast } from "sonner";

import { CustomPagination } from "@/components/shared/display/custom-pagination";
import { StatusBadge } from "@/components/shared/display/status-badge";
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
import { formatVnd } from "@/lib/format";
import { listItemMotion, TRANSITION_EXIT } from "@/lib/ui/motion";
import { TRANSFER_STATUS_TONE } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { TransferDirectionDto, TransferDto } from "../../types/transfer.types";

export function TransferHistoryCard({
  direction,
  transfers,
  page,
  totalPages,
  isFetching = false,
  busyTransferId,
  onPageChange,
  onCancel,
  onConfirmReady,
}: {
  direction: TransferDirectionDto;
  transfers: TransferDto[];
  page: number;
  totalPages: number;
  isFetching?: boolean;
  busyTransferId?: string | null;
  onPageChange: (page: number) => void;
  onCancel: (transferId: string) => void;
  onConfirmReady: (transferId: string) => void;
}) {
  const t = useTranslations("transfer.history");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();
  const isIncoming = direction === "INCOMING";

  async function copyTransferId(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      toast.success(t("copiedId"));
    } catch {
      toast.error(t("copyIdError"));
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t(isIncoming ? "receivedDescription" : "description")}</CardDescription>
      </CardHeader>
      <CardContent className={cn("space-y-3", isFetching && "opacity-70 transition-opacity")}>
        {transfers.length === 0 && (
          <p className="text-sm text-muted-foreground">{t(isIncoming ? "receivedEmpty" : "empty")}</p>
        )}
        <AnimatePresence initial={false}>
          {transfers.map((item) => {
            const counterparty = isIncoming ? item.sender : item.recipient;
            const timestamp = isIncoming ? item.completed_at : item.created_at;
            const isRowBusy = busyTransferId === item.id;
            const isSettled = item.status === "SUCCEEDED";
            const amount = !isIncoming && isSettled ? -item.amount_vnd : item.amount_vnd;
            const canCancel =
              !isIncoming &&
              (item.status === "DRAFT" ||
                item.status === "RISK_HELD" ||
                item.status === "READY");
            return (
              <m.div
                key={item.id}
                layout
                {...listItemMotion}
                className="flex flex-col justify-between gap-3 border p-4 sm:flex-row sm:items-center"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-medium">
                      {isIncoming
                        ? t("fromSender", { name: counterparty?.display_name ?? t("unknownSender") })
                        : counterparty?.display_name}
                    </p>
                    <AnimatePresence mode="wait" initial={false}>
                      <m.span
                        key={item.status}
                        className="inline-flex"
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        exit={{ opacity: 0, transition: TRANSITION_EXIT }}
                      >
                        <StatusBadge
                          tone={TRANSFER_STATUS_TONE[item.status]}
                          className="text-xs"
                        >
                          {t(`status.${item.status}`)}
                        </StatusBadge>
                      </m.span>
                    </AnimatePresence>
                  </div>
                  <div className="flex flex-wrap gap-x-2 text-xs text-muted-foreground tabular-nums">
                    {counterparty && (
                      <span>{counterparty.bank_code} {counterparty.masked_identifier}</span>
                    )}
                    {timestamp && (
                      <time dateTime={timestamp}>
                        {isIncoming
                          ? t("completedAt", { date: formatDateTime(timestamp) })
                          : formatDateTime(timestamp)}
                      </time>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
                    <span className="shrink-0">{t("transferId")}</span>
                    <code className="min-w-0 select-text [overflow-wrap:anywhere]">{item.id}</code>
                    <Button
                      type="button"
                      size="icon-xs"
                      variant="ghost"
                      aria-label={t("copyId")}
                      title={t("copyId")}
                      onClick={() => void copyTransferId(item.id)}
                    >
                      <CopySimpleIcon />
                    </Button>
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 sm:shrink-0 sm:justify-end">
                  <m.p layout="position" className="text-base font-semibold tabular-nums">
                    {formatVnd(amount, locale, isIncoming || isSettled ? "always" : "never")}
                  </m.p>
                  <div className="flex flex-wrap items-center gap-2">
                    {!isIncoming && item.status === "READY" && (
                      <Button
                        size="sm"
                        disabled={isRowBusy}
                        onClick={() => onConfirmReady(item.id)}
                      >
                        {t("confirmReady")}
                      </Button>
                    )}
                    {canCancel && (
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={isRowBusy}
                        onClick={() => onCancel(item.id)}
                      >
                        {item.status === "RISK_HELD" ? t("cancelHold") : t("cancel")}
                      </Button>
                    )}
                  </div>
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
