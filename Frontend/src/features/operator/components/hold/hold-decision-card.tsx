"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { CheckCircleIcon, InfoIcon, XCircleIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { FormField } from "@/components/shared/forms/form-field";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatVnd } from "@/lib/format";
import { fadeMotion } from "@/lib/ui/motion";
import { cn } from "@/lib/utils";
import type { OpsHoldTransferDto } from "../../types";

// Transfer-only decision; does not change global recipient restriction.
export function HoldDecisionCard({
  transfer,
  customerName,
  isPending,
  onDecide,
}: {
  transfer: OpsHoldTransferDto;
  customerName: string;
  isPending?: boolean;
  onDecide: (decision: "APPROVE" | "REJECT", reason: string) => Promise<boolean>;
}) {
  const t = useTranslations("operator.holds.decision");
  const tStatus = useTranslations("operator.holds.status");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();
  const [reason, setReason] = useState("");
  const [reasonMissing, setReasonMissing] = useState(false);

  const formatTime = (iso: string) => formatDateTime(iso, { timeStyle: "short" });

  const decide = async (decision: "APPROVE" | "REJECT") => {
    if (!reason.trim()) {
      setReasonMissing(true);
      return;
    }
    const ok = await onDecide(decision, reason.trim());
    if (ok) {
      setReason("");
      setReasonMissing(false);
    }
  };

  const isHeld = transfer.status === "RISK_HELD";
  const awaitsConfirmation = transfer.status === "READY";
  const isCompleted = transfer.status === "SUCCEEDED";
  const isApproved = awaitsConfirmation || isCompleted;
  const isRejected = transfer.status === "REJECTED";
  const reviewer = transfer.reviewed_by_name ?? "OPS";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent>
        <AnimatePresence mode="wait" initial={false}>
          {isHeld ? (
            <m.div key="pending" {...fadeMotion} className="space-y-4">
              <FormField
                htmlFor="hold-decision-reason"
                label={t("reason")}
                error={reasonMissing ? t("reasonRequired") : undefined}
              >
                <Textarea
                  id="hold-decision-reason"
                  rows={3}
                  value={reason}
                  disabled={isPending}
                  onChange={(e) => {
                    setReason(e.target.value);
                    if (reasonMissing) setReasonMissing(false);
                  }}
                  placeholder={t("reasonPlaceholder")}
                  aria-invalid={reasonMissing}
                  className="bg-card p-3 text-sm md:text-sm"
                />
              </FormField>

              <div className="space-y-1 border border-brand-sky/45 bg-brand-sky/10 p-3">
                <p className="flex items-center gap-1.5 text-xs font-semibold text-primary dark:text-brand-sky">
                  <InfoIcon className="size-4 shrink-0 text-brand-sky" aria-hidden />
                  {t("infoTitle")}
                </p>
                <p className="text-xs">
                  {t("infoBody", { deadline: formatTime(transfer.expires_at) })}
                </p>
              </div>

              <div className="grid grid-cols-1 gap-2 min-[375px]:grid-cols-2 sm:flex">
                <Button disabled={isPending} onClick={() => void decide("APPROVE")}>
                  {t("approve")}
                </Button>
                <Button
                  variant="outline"
                  disabled={isPending}
                  className="text-destructive hover:text-destructive"
                  onClick={() => void decide("REJECT")}
                >
                  {t("reject")}
                </Button>
              </div>
              {isPending && (
                <p role="status" className="text-xs text-muted-foreground">
                  {t("submitting")}
                </p>
              )}
            </m.div>
          ) : (
            <m.div
              key={transfer.status}
              {...fadeMotion}
              className={cn(
                "space-y-1.5 border p-4 text-sm",
                isApproved
                  ? "border-emerald-600/35 bg-emerald-500/10 dark:border-emerald-400/35 dark:bg-emerald-500/12"
                  : isRejected
                    ? "border-destructive/35 bg-destructive/8 dark:border-destructive/40 dark:bg-destructive/10"
                    : "border-border bg-secondary/50",
              )}
            >
              <p
                className={cn(
                  "flex items-center gap-2 font-medium",
                  isApproved
                    ? "text-emerald-700 dark:text-emerald-300"
                    : isRejected
                      ? "text-destructive"
                      : "text-foreground",
                )}
              >
                {isApproved ? (
                  <CheckCircleIcon className="size-4 shrink-0" aria-hidden />
                ) : isRejected ? (
                  <XCircleIcon className="size-4 shrink-0" aria-hidden />
                ) : (
                  <InfoIcon className="size-4 shrink-0" aria-hidden />
                )}
                {isApproved
                  ? t("approvedTitle", { by: reviewer })
                  : isRejected
                    ? t("rejectedTitle", { by: reviewer })
                    : t("closedTitle", { status: tStatus(transfer.status) })}
              </p>
              {awaitsConfirmation && (
                <p>
                  {t("approvedBody", {
                    customer: customerName,
                    deadline: formatTime(transfer.expires_at),
                  })}
                </p>
              )}
              {isCompleted && <p>{t("completedBody", { customer: customerName })}</p>}
              {isRejected && (
                <p>
                  {t("rejectedBody", {
                    customer: customerName,
                    amount: formatVnd(transfer.amount_vnd, locale),
                  })}
                </p>
              )}
              {transfer.review_reason && (
                <p className="text-xs text-muted-foreground [overflow-wrap:anywhere]">
                  {t("reasonLine", { reason: transfer.review_reason })}
                </p>
              )}
            </m.div>
          )}
        </AnimatePresence>
      </CardContent>
    </Card>
  );
}
