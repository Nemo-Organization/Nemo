"use client";

import { useLocale, useTranslations } from "next-intl";
import { FileTextIcon } from "@phosphor-icons/react/ssr";

import { EvidenceImage } from "@/components/shared/display/evidence-image";
import { StateBox } from "@/components/shared/feedback/state-box";
import { StatusBadge } from "@/components/shared/display/status-badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { formatVnd } from "@/lib/format";
import { FINDING_TONE } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { OpsAnalysisDto, OpsHoldTransferDto } from "../../types";

// Source evidence for a report or a held transfer. `context` picks the copy.
export function EvidenceCard({
  analysis,
  linkedTransfer,
  linkedOrderReference,
  context,
  stickyScroll = false,
}: {
  analysis: OpsAnalysisDto | null;
  linkedTransfer?: OpsHoldTransferDto | null;
  linkedOrderReference?: string | null;
  context: "report" | "hold";
  stickyScroll?: boolean;
}) {
  const t = useTranslations("operator.evidence");
  const transferStatus = useTranslations("operator.holds.status");
  const findingLabel = useTranslations("transfer.analysis.verdict");
  const locale = useLocale();
  const formatDateTime = useDateTimeFormatter();

  const orderRef =
    linkedOrderReference ?? analysis?.official_facts.order_reference ?? null;
  const hasTranscription = Boolean(analysis?.evidence?.transcription?.trim());
  const quoteText = hasTranscription
    ? analysis!.evidence!.transcription
    : (analysis?.evidence?.quotes[0]?.text ?? "");
  const textSource = hasTranscription ? "transcription" : "customerText";

  return (
    <Card className={cn(stickyScroll && "lg:max-h-[calc(100dvh-6.5rem)]")}>
      <CardHeader className={cn(stickyScroll && "shrink-0")}>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t(`description.${context}`)}</CardDescription>
      </CardHeader>
      <CardContent
        className={cn(
          "space-y-4",
          stickyScroll && "min-h-0 flex-1 lg:overflow-y-auto",
        )}
      >
        {!analysis ? (
          <StateBox
            icon={FileTextIcon}
            title={t(`empty.${context}`)}
            hint={context === "hold" ? t("emptyHint") : undefined}
          />
        ) : (
          <>
            {analysis.evidence_available && (
              <EvidenceImage
                analysisId={analysis.id}
                alt={t("imageAlt")}
                openLabel={t("openOriginal")}
              />
            )}

            {quoteText && (
              <figure className="space-y-1 border-l-2 border-brand-sky bg-secondary/60 px-3 py-2.5">
                <blockquote className="text-sm font-medium [overflow-wrap:anywhere]">
                  {quoteText}
                </blockquote>
                <figcaption className="text-xs text-muted-foreground">
                  {t(`textSource.${textSource}`)}
                </figcaption>
              </figure>
            )}

            <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
              {analysis.created_at && (
                <div className="min-w-0">
                  <dt className="text-xs text-muted-foreground">{t("submittedAt")}</dt>
                  <dd>{formatDateTime(analysis.created_at)}</dd>
                </div>
              )}
              {linkedTransfer && (
                <div className="min-w-0">
                  <dt className="text-xs text-muted-foreground">{t("linkedTransfer")}</dt>
                  <dd className="tabular-nums">
                    {formatVnd(linkedTransfer.amount_vnd, locale)} ({transferStatus(linkedTransfer.status)})
                  </dd>
                </div>
              )}
              {orderRef && (
                <div className="min-w-0">
                  <dt className="text-xs text-muted-foreground">{t("linkedOrder")}</dt>
                  <dd className="font-mono text-xs [overflow-wrap:anywhere]">{orderRef}</dd>
                </div>
              )}
            </dl>

            <div className="space-y-1.5 border p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-medium text-muted-foreground">
                  {t("customerAnalysis")}
                </p>
                <StatusBadge
                  tone={FINDING_TONE[analysis.finding]}
                  className="h-auto min-h-5 max-w-full whitespace-normal"
                >
                  {findingLabel(analysis.finding)}
                </StatusBadge>
              </div>
              {analysis.evidence?.claimed_purpose && (
                <p className="text-sm [overflow-wrap:anywhere]">
                  {analysis.evidence.claimed_purpose}
                </p>
              )}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
