"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { CaretRightIcon, WarningIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { Collapse } from "@/components/motion/collapse";
import { StatusBadge } from "@/components/shared/display/status-badge";
import {
  SystemNotesBox,
  type SystemNoteItem,
} from "@/components/shared/display/system-notes-box";
import { Badge } from "@/components/ui/badge";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import {
  isSystemEvidenceText,
  partitionEvidenceText,
  useEvidenceText,
} from "@/hooks/use-evidence-text";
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
  const allFindings = dossier?.findings ?? [];
  const aiFindings = allFindings.filter((f) => !isSystemEvidenceText(f.statement));
  const systemFindings = allFindings.filter((f) => isSystemEvidenceText(f.statement));
  const checks = partitionEvidenceText(dossier?.recommended_checks ?? []);
  const missing = partitionEvidenceText(run.missing_information);
  const limitations = partitionEvidenceText(
    Array.from(new Set([...(dossier?.limitations ?? []), ...trace.limitations])),
  );
  const activity = dossier?.activity ?? [];
  const citationWarningCount = Math.max(
    run.citation_warnings.length,
    dossier?.citation_warnings.length ?? 0,
  );

  const systemNotesMap = new Map<string, SystemNoteItem>();
  for (const finding of systemFindings) {
    const meta = finding.source_ids.length
      ? `${t("findings.sources")} ${finding.source_ids
          .map((sourceId) => {
            const src = sourceMap.get(sourceId);
            return `${sourceId}${src ? ` (${t(`sourceKind.${src.kind}`)})` : ""}`;
          })
          .join(", ")}`
      : undefined;
    systemNotesMap.set(finding.statement, {
      key: finding.id,
      text: evidenceText(finding.statement),
      meta,
    });
  }
  for (const raw of [...checks.systemItems, ...missing.systemItems, ...limitations.systemItems]) {
    if (!systemNotesMap.has(raw)) {
      systemNotesMap.set(raw, { key: raw, text: evidenceText(raw) });
    }
  }
  const systemNotes = Array.from(systemNotesMap.values());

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

      {(aiFindings.length > 0 || allFindings.length === 0) && (
        <m.section variants={itemVariants} className="space-y-2">
          <h3 className={SECTION_TITLE}>{t("findings.title")}</h3>
          {aiFindings.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("findings.empty")}</p>
          ) : (
            <ul className="space-y-2">
              {aiFindings.map((finding) => (
                <li
                  key={finding.id}
                  className="flex flex-col items-start gap-2 border p-3 sm:flex-row sm:gap-3"
                >
                  <StatusBadge tone={RELATION_TONE[finding.relation]} className="shrink-0">
                    {t(`relation.${finding.relation}`)}
                  </StatusBadge>
                  <div className="min-w-0 space-y-1">
                    <p className="text-sm [overflow-wrap:anywhere]">{finding.statement}</p>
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
      )}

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
                  className="flex flex-col items-start gap-2 px-3 py-2.5 text-sm sm:flex-row sm:items-start sm:justify-between sm:gap-3"
                >
                  <p className="min-w-0 [overflow-wrap:anywhere]">
                    <span className="font-mono text-xs font-semibold">
                      {shortId(item.report_id)}
                    </span>
                    <span className="text-muted-foreground">: </span>
                    {item.summary ?? evidenceText(item.rationale)}
                  </p>
                  {item.status && (
                    <ReportStatusBadge status={item.status} className="shrink-0" />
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

      {checks.aiItems.length > 0 && (
        <m.section variants={itemVariants} className="space-y-2">
          <h3 className={SECTION_TITLE}>{t("checks")}</h3>
          <ol className="list-decimal space-y-1 border bg-secondary/40 py-3 pr-3 pl-8 text-sm [overflow-wrap:anywhere]">
            {checks.aiItems.map((check) => (
              <li key={check}>{check}</li>
            ))}
          </ol>
        </m.section>
      )}

      {missing.aiItems.length > 0 && (
        <m.section variants={itemVariants} className="space-y-2">
          <h3 className={SECTION_TITLE}>{t("missing")}</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground [overflow-wrap:anywhere]">
            {missing.aiItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </m.section>
      )}

      {limitations.aiItems.length > 0 && (
        <m.section variants={itemVariants} className="space-y-2">
          <h3 className={SECTION_TITLE}>{t("limitations")}</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground [overflow-wrap:anywhere]">
            {limitations.aiItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </m.section>
      )}

      {systemNotes.length > 0 && (
        <m.section variants={itemVariants}>
          <SystemNotesBox notes={systemNotes} />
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
                      <span className="text-muted-foreground [overflow-wrap:anywhere]">
                        {evidenceText(item.summary)}
                      </span>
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
