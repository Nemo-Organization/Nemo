"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import {
  CaretRightIcon,
  InfoIcon,
  WarningIcon,
} from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { Collapse } from "@/components/motion/collapse";
import { StatusBadge } from "@/components/shared/display/status-badge";
import { Badge } from "@/components/ui/badge";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { useEvidenceText } from "@/hooks/use-evidence-text";
import { shortId } from "@/lib/format";
import { itemVariants } from "@/lib/ui/motion";
import {
  ACTIVITY_STATUS_TONE,
  RELATION_TONE,
  type SemanticTone,
} from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import { INVESTIGATION_LIMITS } from "../../constants/operator.constants";
import type { InvestigationDto, TraceDto } from "../../types";
import { ReportStatusBadge } from "../report/report-status-badge";
import { TraceResultSection } from "./trace-result-section";

const SECTION_TITLE =
  "text-xs font-semibold uppercase tracking-wide text-muted-foreground";

const RUN_STATUS_TONE: Record<InvestigationDto["status"], SemanticTone> = {
  SUCCEEDED: "primary",
  PENDING: "warn",
  FAILED: "danger",
  TIMED_OUT: "warn",
};

export function InvestigationFindings({
  run,
  trace,
}: {
  run: InvestigationDto;
  trace: TraceDto;
}) {
  const t = useTranslations("operator.investigation");
  const evidenceText = useEvidenceText();
  const formatDateTime = useDateTimeFormatter();
  const [showActivity, setShowActivity] = useState(false);

  const dossier = run.dossier;
  const sourceMap = new Map((dossier?.sources ?? []).map((s) => [s.id, s]));
  const findings = dossier?.findings ?? [];
  const recommendedChecks = dossier?.recommended_checks ?? [];
  const activity = dossier?.activity ?? [];
  const limitations = Array.from(
    new Set([...(dossier?.limitations ?? []), ...trace.limitations]),
  );
  const citationWarningCount = Math.max(
    run.citation_warnings.length,
    dossier?.citation_warnings.length ?? 0,
  );

  return (
    <>
      <m.div
        variants={itemVariants}
        className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground"
      >
        <StatusBadge tone={RUN_STATUS_TONE[run.status]}>{t(`runStatus.${run.status}`)}</StatusBadge>
        {activity.length > 0 && (
          <span className="tabular-nums">
            {t("activityCount", {
              count: activity.length,
              maxTools: INVESTIGATION_LIMITS.toolCalls,
            })}
          </span>
        )}
        {run.ran_at && <span>({formatDateTime(run.ran_at)})</span>}
      </m.div>

      <m.section variants={itemVariants} className="space-y-2">
        <h3 className={SECTION_TITLE}>{t("findings.title")}</h3>
        {findings.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("findings.empty")}</p>
        ) : (
          <ul className="space-y-2">
            {findings.map((finding) => (
              <li key={finding.id} className="flex items-start gap-3 border p-3">
                <StatusBadge tone={RELATION_TONE[finding.relation]} className="shrink-0">
                  {t(`relation.${finding.relation}`)}
                </StatusBadge>
                <div className="min-w-0 space-y-1">
                  <p className="text-sm">{evidenceText(finding.statement)}</p>
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
                    <span>{t("findings.sources")}</span>
                    {finding.source_ids.map((sourceId) => {
                      const src = sourceMap.get(sourceId);
                      return (
                        <span key={sourceId} className="font-mono">
                          {sourceId}
                          {src ? ` (${t(`sourceKind.${src.kind}`)})` : ""}
                        </span>
                      );
                    })}
                    {finding.signal && (
                      <Badge variant="outline" className="text-[11px]">
                        {t(`signal.${finding.signal}`)}
                      </Badge>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </m.section>

      <m.section variants={itemVariants} className="space-y-2">
        <h3 className={SECTION_TITLE}>
          {t("related.title", { count: run.related_reports.length })}
        </h3>
        {run.related_reports.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("related.empty")}</p>
        ) : (
          <>
            <ul className="divide-y border">
              {run.related_reports.map((item) => (
                <li
                  key={item.report_id}
                  className="flex items-start justify-between gap-3 px-3 py-2.5 text-sm"
                >
                  <p>
                    <span className="font-mono text-xs font-semibold">
                      {shortId(item.report_id)}
                    </span>
                    <span className="text-muted-foreground">: </span>
                    {item.summary ?? evidenceText(item.rationale)}
                  </p>
                  {item.status && (
                    <ReportStatusBadge status={item.status} />
                  )}
                </li>
              ))}
            </ul>
            <p className="text-xs text-muted-foreground">{t("related.note")}</p>
          </>
        )}
      </m.section>

      <m.section variants={itemVariants} className="space-y-3">
        <h3 className={SECTION_TITLE}>{t("trace.title")}</h3>
        <TraceResultSection trace={trace} />
      </m.section>

      {recommendedChecks.length > 0 && (
        <m.section variants={itemVariants} className="space-y-2">
          <h3 className={SECTION_TITLE}>{t("checks")}</h3>
          <ol className="list-decimal space-y-1 border bg-secondary/40 py-3 pr-3 pl-8 text-sm">
            {recommendedChecks.map((check) => (
              <li key={check}>{check}</li>
            ))}
          </ol>
        </m.section>
      )}

      {run.missing_information.length > 0 && (
        <m.section variants={itemVariants} className="space-y-2">
          <h3 className={SECTION_TITLE}>{t("missing")}</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
            {run.missing_information.map((item) => (
              <li key={item}>{evidenceText(item)}</li>
            ))}
          </ul>
        </m.section>
      )}

      {limitations.length > 0 && (
        <m.section
          variants={itemVariants}
          className="space-y-1.5 border border-sky-500/30 bg-sky-500/5 p-3"
        >
          <p className="flex items-center gap-1.5 text-xs font-semibold text-sky-700 dark:text-sky-400">
            <InfoIcon className="size-4" aria-hidden />
            {t("limitations")}
          </p>
          <ul className="list-disc space-y-1 pl-5 text-xs">
            {limitations.map((item) => (
              <li key={item}>{evidenceText(item)}</li>
            ))}
          </ul>
        </m.section>
      )}

      {activity.length > 0 && (
        <m.section variants={itemVariants}>
          <button
            type="button"
            onClick={() => setShowActivity((value) => !value)}
            aria-expanded={showActivity}
            className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <CaretRightIcon
              className={cn(
                "size-3.5 transition-transform duration-200",
                showActivity && "rotate-90",
              )}
              aria-hidden
            />
            {t("activity", { count: activity.length })}
          </button>
          <AnimatePresence initial={false}>
            {showActivity && (
              <Collapse key="activity">
                <ol className="space-y-1.5 pt-2.5">
                  {activity.map((item) => (
                    <li key={item.step} className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="tabular-nums text-muted-foreground">{item.step}.</span>
                      <span>{t(`tool.${item.tool}`)}</span>
                      <StatusBadge tone={ACTIVITY_STATUS_TONE[item.status]}>
                        {t(`activityStatus.${item.status}`)}
                      </StatusBadge>
                      <span className="text-muted-foreground">{evidenceText(item.summary)}</span>
                    </li>
                  ))}
                </ol>
              </Collapse>
            )}
          </AnimatePresence>
        </m.section>
      )}

      {citationWarningCount > 0 && (
        <m.p
          variants={itemVariants}
          className="flex items-center gap-2 border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-xs text-amber-700 dark:text-amber-400"
        >
          <WarningIcon className="size-4 shrink-0" aria-hidden />
          {t("citationWarnings", { count: citationWarningCount })}
        </m.p>
      )}
    </>
  );
}
