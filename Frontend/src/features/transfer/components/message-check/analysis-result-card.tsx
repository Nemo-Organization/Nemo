"use client";

import { useTranslations } from "next-intl";
import { FlagIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { MotionCard } from "@/components/motion/motion-card";
import { EvidenceImage } from "@/components/shared/display/evidence-image";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import { cardMotion, itemVariants } from "@/lib/ui/motion";
import { FINDING_TONE, TONE_LEFT_BORDER } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { AnalysisDto } from "../../types/transfer.types";
import { AnalysisDossierSections } from "./analysis-dossier-sections";
import { OfficialFactsBox } from "./official-facts-box";

export function AnalysisResultCard({
  result,
  history,
  onSelectHistory,
  onCreateReport,
}: {
  result: AnalysisDto | null;
  history: AnalysisDto[];
  onSelectHistory: (id: string) => void;
  onCreateReport: (analysis: AnalysisDto) => void;
}) {
  const t = useTranslations("transfer.analysis");

  return (
    <div className="space-y-4">
      <AnimatePresence mode="wait" initial={false}>
        {result ? (
          <AnalysisDetailCard
            key={result.id}
            result={result}
            onCreateReport={onCreateReport}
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

      {history.length > 1 && (
        <div className="space-y-2 border bg-card p-3.5">
          <p className="text-xs font-medium text-muted-foreground">{t("historyLabel")}</p>
          <div className="flex flex-wrap gap-1.5">
            {history.slice(0, 6).map((item) => (
              <Button
                key={item.id}
                type="button"
                size="sm"
                variant={item.id === result?.id ? "default" : "outline"}
                onClick={() => onSelectHistory(item.id)}
                className="h-8 max-w-full truncate px-2.5 font-mono text-xs sm:h-7 sm:px-2"
              >
                {shortId(item.id)} - {t(`verdict.${item.finding}`)}
              </Button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function AnalysisDetailCard({
  result,
  onCreateReport,
}: {
  result: AnalysisDto;
  onCreateReport: (analysis: AnalysisDto) => void;
}) {
  const t = useTranslations("transfer.analysis");
  const formatDateTime = useDateTimeFormatter();
  const evidence = result.evidence;
  const findingTone = FINDING_TONE[result.finding];

  return (
    <MotionCard
      {...cardMotion}
      className={cn("border-l-4", TONE_LEFT_BORDER[findingTone])}
    >
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2.5">
          <div className="min-w-0 space-y-1">
            <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
            <CardDescription className="font-mono text-xs">
              {shortId(result.id)}
              {result.created_at ? ` - ${formatDateTime(result.created_at)}` : ""}
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 sm:justify-end">
            {result.status !== "SUCCEEDED" && (
              <StatusBadge tone={result.status === "FAILED" ? "danger" : "warn"}>
                {t(`runStatus.${result.status}`)}
              </StatusBadge>
            )}
            <StatusBadge tone={findingTone}>{t(`verdict.${result.finding}`)}</StatusBadge>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4 text-sm">
        {evidence && (
          <>
            <m.div
              variants={itemVariants}
              className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2"
            >
              <div className="min-w-0 space-y-1 border p-3">
                <p className="text-xs text-muted-foreground">{t("requestedAction")}</p>
                <p className="font-medium">{t(`actions.${evidence.requested_action}`)}</p>
                {evidence.additional_actions && evidence.additional_actions.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-1">
                    {evidence.additional_actions.map((action) => (
                      <Badge key={action} variant="secondary" className="text-[11px]">
                        {t(`actions.${action}`)}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
              <div className="min-w-0 space-y-1 border p-3">
                <p className="text-xs text-muted-foreground">{t("claimedPurpose")}</p>
                <p className="font-medium [overflow-wrap:anywhere]">
                  {evidence.claimed_purpose || "-"}
                </p>
                {evidence.claimed_transfer_direction &&
                  evidence.claimed_transfer_direction !== "UNKNOWN" && (
                    <p className="text-xs text-muted-foreground">
                      {t("claimedDirection")}:{" "}
                      {t(`directions.${evidence.claimed_transfer_direction}`)}
                    </p>
                  )}
              </div>
            </m.div>

            <m.div variants={itemVariants} className="space-y-1.5">
              <p className="text-xs font-medium text-muted-foreground">{t("references")}</p>
              {evidence.extracted_references.length ? (
                <div className="flex flex-wrap gap-1.5">
                  {evidence.extracted_references.map((ref) => (
                    <Badge
                      key={ref}
                      variant="secondary"
                      className="h-auto max-w-full whitespace-normal break-all py-0.5 font-mono text-xs"
                    >
                      {ref}
                    </Badge>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">{t("noReferences")}</p>
              )}
            </m.div>
          </>
        )}

        <OfficialFactsBox facts={result.official_facts} />
        <AnalysisDossierSections evidence={evidence} dossier={result.dossier} />

        {result.evidence_available && (
          <m.div variants={itemVariants}>
            <EvidenceImage
              analysisId={result.id}
              title={t("evidenceImage")}
              alt={t("evidenceImage")}
              openLabel={t("openEvidence")}
            />
          </m.div>
        )}

        <m.p variants={itemVariants} className="text-xs text-muted-foreground">
          {t("disclaimer")}
        </m.p>
      </CardContent>

      <CardFooter className="flex-wrap border-t pt-4">
        <Button
          variant="outline"
          className="w-full sm:w-auto"
          onClick={() => onCreateReport(result)}
        >
          <FlagIcon data-icon="inline-start" aria-hidden />
          {t("reportCta")}
        </Button>
      </CardFooter>
    </MotionCard>
  );
}
