"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { AnimatePresence, m } from "motion/react";

import { Collapse } from "@/components/motion/collapse";
import { MotionCard } from "@/components/motion/motion-card";
import { StatusBadge } from "@/components/shared/display/status-badge";
import {
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatBaselineVnd, formatVnd } from "@/lib/format";
import { cardMotion, itemVariants } from "@/lib/ui/motion";
import {
  DECISION_TONE,
  TONE_LEFT_BORDER,
  type SemanticTone,
} from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { RiskAssessmentDto, TransferDto } from "../../types/transfer.types";
import { requiresAcknowledgement } from "./assessment-state";
import { RiskActionFooter } from "./risk-action-footer";
import { RiskSignalGroup } from "./risk-signal-group";

export function RiskAssessmentCard({
  transfer,
  isBusy,
  onReassess,
  onConfirm,
  onCancel,
  onReset,
}: {
  transfer: TransferDto | null;
  isBusy?: boolean;
  onReassess: () => void;
  onConfirm: (acknowledgedAssessmentId?: string) => void;
  onCancel: () => void;
  onReset: () => void;
}) {
  const t = useTranslations("transfer.risk");
  const [ackedAssessmentId, setAckedAssessmentId] = useState<string | null>(null);

  return (
    <AnimatePresence mode="wait" initial={false}>
      {transfer && transfer.assessment ? (
        <AssessedTransferCard
          key={transfer.id}
          transfer={transfer}
          assessment={transfer.assessment}
          isBusy={Boolean(isBusy)}
          acknowledged={ackedAssessmentId === transfer.assessment.id}
          onAcknowledge={(checked) =>
            setAckedAssessmentId(checked ? transfer.assessment!.id : null)
          }
          onReassess={onReassess}
          onConfirm={onConfirm}
          onCancel={onCancel}
          onReset={onReset}
        />
      ) : (
        <MotionCard key="empty" {...cardMotion}>
          <CardHeader>
            <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
            <CardDescription>{t("empty")}</CardDescription>
          </CardHeader>
        </MotionCard>
      )}
    </AnimatePresence>
  );
}

function AssessedTransferCard({
  transfer,
  assessment,
  isBusy,
  acknowledged,
  onAcknowledge,
  onReassess,
  onConfirm,
  onCancel,
  onReset,
}: {
  transfer: TransferDto;
  assessment: RiskAssessmentDto;
  isBusy: boolean;
  acknowledged: boolean;
  onAcknowledge: (checked: boolean) => void;
  onReassess: () => void;
  onConfirm: (acknowledgedAssessmentId?: string) => void;
  onCancel: () => void;
  onReset: () => void;
}) {
  const t = useTranslations("transfer.risk");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();

  const recipientReasons = assessment.reasons
    .filter((r) => r.code === "RECIPIENT_WARNING" || r.code === "RECIPIENT_HOLD")
    .map((r) => t(`reason.${r.code}`));
  const behavioralReasons = assessment.reasons
    .filter((r) => r.code === "AMOUNT_ABOVE_BASELINE")
    .map((r) => t(`reason.${r.code}`));

  const recipientTone: SemanticTone =
    assessment.recipient_signal === "HOLD"
      ? "danger"
      : assessment.recipient_signal === "WARN"
        ? "warn"
        : "muted";
  const behaviorTone: SemanticTone =
    assessment.behavior_signal === "ANOMALOUS" ? "warn" : "muted";

  const isDraft = transfer.status === "DRAFT";
  const isHeld = transfer.status === "RISK_HELD";
  const isTerminal =
    transfer.status === "SUCCEEDED" ||
    transfer.status === "CANCELED" ||
    transfer.status === "REJECTED" ||
    transfer.status === "EXPIRED";

  const needsAck = requiresAcknowledgement(transfer);
  const decisionTone = DECISION_TONE[assessment.decision];

  const headerKey =
    transfer.status === "READY"
      ? "ready"
      : isHeld
        ? "hold"
        : assessment.decision === "HOLD"
          ? "holdDraft"
          : assessment.decision === "WARN"
            ? "warn"
            : "allow";

  const showSignals =
    assessment.decision !== "ALLOW" ||
    assessment.behavior_signal === "INSUFFICIENT_HISTORY" ||
    recipientReasons.length > 0 ||
    behavioralReasons.length > 0;

  return (
    <MotionCard
      {...cardMotion}
      className={cn("border-l-4", TONE_LEFT_BORDER[decisionTone])}
    >
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <div className="space-y-1">
            <CardTitle className="text-base font-semibold">
              {t(`${headerKey}.title`)}
            </CardTitle>
            <CardDescription>{t(`${headerKey}.description`)}</CardDescription>
          </div>
          <StatusBadge tone={decisionTone}>{assessment.decision}</StatusBadge>
        </div>
      </CardHeader>

      <CardContent>
        <div className="space-y-4">
          {showSignals && (
            <m.div
              variants={itemVariants}
              className="grid grid-cols-1 gap-4 sm:grid-cols-2"
            >
              <RiskSignalGroup
                title={t("recipientWarnings")}
                signalLabel={t(`recipientSignal.${assessment.recipient_signal}`)}
                tone={recipientTone}
                messages={recipientReasons}
              />
              <RiskSignalGroup
                title={t("behavioralWarnings")}
                signalLabel={t(`behaviorSignal.${assessment.behavior_signal}`)}
                tone={behaviorTone}
                messages={behavioralReasons}
              />
            </m.div>
          )}

          {assessment.behavior_baseline && (
            <m.div variants={itemVariants} className="space-y-2 border bg-secondary/40 p-3.5 text-sm">
              <p className="font-medium">{t("baseline.title")}</p>
              <p>{t("baseline.history", {
                count: assessment.behavior_baseline.sample_count,
                days: assessment.behavior_baseline.history_window_days,
              })}</p>
              {assessment.behavior_signal === "INSUFFICIENT_HISTORY" && (
                <p>{t("baseline.insufficient", {
                  count: assessment.behavior_baseline.sample_count,
                  minimum: assessment.behavior_baseline.min_observations,
                })}</p>
              )}
              {assessment.behavior_baseline.median_vnd !== null && (
                <p>{t("baseline.median", { amount: formatBaselineVnd(assessment.behavior_baseline.median_vnd, locale) })}</p>
              )}
              {assessment.behavior_baseline.threshold_vnd !== null && (
                <p>{t("baseline.threshold", { amount: formatBaselineVnd(assessment.behavior_baseline.threshold_vnd, locale) })}</p>
              )}
              <p className="text-xs text-muted-foreground">{t("baseline.policy", {
                multiplier: assessment.behavior_baseline.median_multiplier,
                minimum: formatBaselineVnd(assessment.behavior_baseline.min_anomaly_vnd, locale),
              })}</p>
            </m.div>
          )}

          {(isHeld || (isDraft && assessment.decision === "HOLD")) && (
            <m.div
              variants={itemVariants}
              className="space-y-1 border border-destructive/30 bg-destructive/5 p-3.5 text-sm"
            >
              <p className="font-medium tabular-nums">
                {t("reservedAmount", {
                  amount: formatVnd(
                    isHeld ? transfer.reserved_amount_vnd : transfer.amount_vnd,
                    locale,
                  ),
                })}
              </p>
              <p className="text-xs text-muted-foreground">
                {t("deadline", { date: formatDateTime(transfer.expires_at) })}
              </p>
            </m.div>
          )}

          {assessment.decision === "ALLOW" && isDraft && (
            <m.p variants={itemVariants} className="text-xs text-muted-foreground">
              {t("allowDisclaimer")}
            </m.p>
          )}

          {transfer.review_reason && (
            <m.p variants={itemVariants} className="border bg-secondary/40 p-3 text-xs">
              {t("reviewNote", { reason: transfer.review_reason })}
            </m.p>
          )}
        </div>

        <AnimatePresence initial={false}>
          {needsAck && (
            <Collapse key={`ack-${assessment.id}`}>
              <div className="pt-4">
                <label className="flex cursor-pointer items-start gap-2.5 border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
                  <input
                    type="checkbox"
                    checked={acknowledged}
                    onChange={(e) => onAcknowledge(e.target.checked)}
                    disabled={isBusy}
                    className="mt-1 size-4 accent-amber-600 dark:accent-amber-400"
                  />
                  <span>{t("acknowledge")}</span>
                </label>
              </div>
            </Collapse>
          )}

          {isTerminal && (
            <Collapse key={`status-${transfer.status}`}>
              <div className="pt-4">
                <p className="border bg-secondary/45 p-3 text-sm font-medium">
                  {t(`status.${transfer.status}`)}
                </p>
              </div>
            </Collapse>
          )}
        </AnimatePresence>
      </CardContent>

      <RiskActionFooter
        transfer={transfer}
        assessment={assessment}
        isBusy={isBusy}
        needsAck={needsAck}
        acknowledged={acknowledged}
        onReassess={onReassess}
        onConfirm={onConfirm}
        onCancel={onCancel}
        onReset={onReset}
      />
    </MotionCard>
  );
}
