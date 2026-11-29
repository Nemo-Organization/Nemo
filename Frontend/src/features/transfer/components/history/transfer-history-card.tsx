"use client";

import { useLocale, useTranslations } from "next-intl";
import { AnimatePresence, m } from "motion/react";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatVnd, shortId } from "@/lib/format";
import { listItemMotion, TRANSITION_EXIT } from "@/lib/ui/motion";
import { TRANSFER_STATUS_TONE } from "@/lib/ui/status-tones";
import type { TransferDto } from "../../types/transfer.types";

export function TransferHistoryCard({
  transfers,
  busyTransferId,
  onCancel,
  onConfirmReady,
}: {
  transfers: TransferDto[];
  busyTransferId?: string | null;
  onCancel: (transferId: string) => void;
  onConfirmReady: (transferId: string) => void;
}) {
  const t = useTranslations("transfer.history");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {transfers.length === 0 && (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        )}
        <AnimatePresence initial={false}>
          {transfers.map((item) => {
            const isRowBusy = busyTransferId === item.id;
            const canCancel =
              item.status === "DRAFT" ||
              item.status === "RISK_HELD" ||
              item.status === "READY";
            return (
              <m.div
                key={item.id}
                layout
                {...listItemMotion}
                className="flex flex-col justify-between gap-3 border p-4 sm:flex-row sm:items-center"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-medium">{item.recipient.display_name}</p>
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
                  <p className="text-xs text-muted-foreground tabular-nums">
                    {shortId(item.id)} | {item.recipient.bank_code}{" "}
                    {item.recipient.masked_identifier} | {formatDateTime(item.created_at)}
                  </p>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 sm:justify-end">
                  <m.p layout="position" className="text-base font-semibold tabular-nums">
                    {formatVnd(item.amount_vnd, locale)}
                  </m.p>
                  {item.status === "READY" && (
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
              </m.div>
            );
          })}
        </AnimatePresence>
      </CardContent>
    </Card>
  );
}
