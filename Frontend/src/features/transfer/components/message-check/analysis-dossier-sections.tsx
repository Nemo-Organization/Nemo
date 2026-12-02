"use client";

import { useTranslations } from "next-intl";
import { m } from "motion/react";

import {
  SystemNotesBox,
  type SystemNoteItem,
} from "@/components/shared/display/system-notes-box";
import {
  isSystemEvidenceText,
  partitionEvidenceText,
  useEvidenceText,
} from "@/hooks/use-evidence-text";
import type { InvestigationDossierDto, ModelEvidenceDto } from "@/lib/api/types";
import { itemVariants } from "@/lib/ui/motion";

export function AnalysisDossierSections({
  evidence,
  dossier,
}: {
  evidence: ModelEvidenceDto | null;
  dossier?: InvestigationDossierDto | null;
}) {
  const t = useTranslations("transfer.analysis");
  const evidenceText = useEvidenceText();

  const missing = partitionEvidenceText(evidence?.missing_information ?? []);
  const checks = partitionEvidenceText(dossier?.recommended_checks ?? []);
  const limitations = partitionEvidenceText(dossier?.limitations ?? []);

  const allFindings = dossier?.findings ?? [];
  const aiFindings = allFindings.filter((f) => !isSystemEvidenceText(f.statement));
  const systemFindingTexts = allFindings
    .filter((f) => isSystemEvidenceText(f.statement))
    .map((f) => f.statement);

  const uniqueSystemTexts = Array.from(
    new Set([
      ...systemFindingTexts,
      ...checks.systemItems,
      ...missing.systemItems,
      ...limitations.systemItems,
    ]),
  );
  const systemNotes: SystemNoteItem[] = uniqueSystemTexts.map((raw) => ({
    key: raw,
    text: evidenceText(raw),
  }));

  return (
    <>
      {evidence && evidence.quotes.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1.5">
          <p className="text-xs font-medium text-muted-foreground">{t("excerpts")}</p>
          <div className="space-y-1.5">
            {evidence.quotes.map((quote, idx) => (
              <blockquote
                key={`${idx}-${quote.text}`}
                className="border-l-2 border-brand-sky bg-secondary/60 px-3 py-2 text-xs [overflow-wrap:anywhere]"
              >
                {quote.text}
              </blockquote>
            ))}
          </div>
        </m.div>
      )}

      {missing.aiItems.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">{t("missingInfo")}</p>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground [overflow-wrap:anywhere]">
            {missing.aiItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </m.div>
      )}

      {aiFindings.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1.5">
          <p className="text-xs font-medium text-muted-foreground">
            {t("dossierFindings")}
          </p>
          <ul className="space-y-1.5 text-xs">
            {aiFindings.map((finding) => (
              <li
                key={finding.id}
                className="border bg-secondary/25 p-2.5 [overflow-wrap:anywhere]"
              >
                <p>{finding.statement}</p>
              </li>
            ))}
          </ul>
        </m.div>
      )}

      {checks.aiItems.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">
            {t("recommendedChecks")}
          </p>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground [overflow-wrap:anywhere]">
            {checks.aiItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </m.div>
      )}

      {limitations.aiItems.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">{t("limitations")}</p>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground [overflow-wrap:anywhere]">
            {limitations.aiItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </m.div>
      )}

      {systemNotes.length > 0 && (
        <m.div variants={itemVariants}>
          <SystemNotesBox notes={systemNotes} />
        </m.div>
      )}
    </>
  );
}
