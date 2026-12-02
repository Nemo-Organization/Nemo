"use client";

import { useTranslations } from "next-intl";

import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import { TONE_BOX, TONE_TEXT, type SemanticTone } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type {
  OpsRiskAssessmentDto,
  RestrictionDto,
} from "../../types";

const RECIPIENT_TONE: Record<OpsRiskAssessmentDto["recipient_signal"], SemanticTone> = {
  HOLD: "danger",
  WARN: "warn",
  NONE: "muted",
};

const BEHAVIOR_TONE: Record<OpsRiskAssessmentDto["behavior_signal"], SemanticTone> = {
  ANOMALOUS: "warn",
  NORMAL: "muted",
  INSUFFICIENT_HISTORY: "muted",
};

function SignalBox({
  title,
  label,
  tone,
  messages,
  emptyText,
  note,
}: {
  title: string;
  label: string;
  tone: SemanticTone;
  messages: string[];
  emptyText: string;
  note?: string;
}) {
  return (
    <div className={cn("space-y-1.5 border p-4 text-sm", TONE_BOX[tone])}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
        <p className="font-medium">{title}</p>
        <span className={cn("text-xs font-semibold", TONE_TEXT[tone])}>
          {label}
        </span>
      </div>
      {messages.length > 0 ? (
        <ul className="space-y-1">
          {messages.map((msg, idx) => (
            <li key={`${idx}-${msg}`}>{msg}</li>
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground">{emptyText}</p>
      )}
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
    </div>
  );
}

// Recipient and behavior signals are assessed independently at hold time.
export function HoldSignalBoxes({
  assessment,
  activeRestriction,
}: {
  assessment: OpsRiskAssessmentDto | null;
  activeRestriction: RestrictionDto | null;
}) {
  const t = useTranslations("operator.holds.signals");
  const tRisk = useTranslations("transfer.risk");
  const formatDateTime = useDateTimeFormatter();

  if (!assessment) return null;

  const recipientMessages = assessment.reasons
    .filter((r) => r.code === "RECIPIENT_WARNING" || r.code === "RECIPIENT_HOLD")
    .map((r) => tRisk(`reason.${r.code}`));
  const behaviorMessages = assessment.reasons
    .filter((r) => r.code === "AMOUNT_ABOVE_BASELINE")
    .map((r) => tRisk(`reason.${r.code}`));

  const restrictionNote =
    activeRestriction && activeRestriction.evidence_report_ids.length > 0
      ? t("recipientSource", {
          reports: activeRestriction.evidence_report_ids.map(shortId).join(", "),
          date: formatDateTime(activeRestriction.created_at, { dateStyle: "medium" }),
        })
      : undefined;

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <SignalBox
        title={t("recipient")}
        label={tRisk(`recipientSignal.${assessment.recipient_signal}`)}
        tone={RECIPIENT_TONE[assessment.recipient_signal]}
        messages={recipientMessages}
        emptyText={t("noReasons")}
        note={restrictionNote}
      />
      <SignalBox
        title={t("behavior")}
        label={tRisk(`behaviorSignal.${assessment.behavior_signal}`)}
        tone={BEHAVIOR_TONE[assessment.behavior_signal]}
        messages={behaviorMessages}
        emptyText={t("noReasons")}
      />
    </div>
  );
}
