"use client";

import { useTranslations } from "next-intl";
import { m } from "motion/react";

import { useEvidenceText } from "@/hooks/use-evidence-text";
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

  return (
    <>
      {evidence && evidence.quotes.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1.5">
          <p className="text-xs font-medium text-muted-foreground">{t("excerpts")}</p>
          <div className="space-y-1.5">
            {evidence.quotes.map((quote, idx) => (
              <blockquote
                key={`${idx}-${quote.text}`}
                className="border-l-2 border-primary/40 bg-secondary/40 px-3 py-2 text-xs"
              >
                {quote.text}
              </blockquote>
            ))}
          </div>
        </m.div>
      )}

      {evidence && evidence.missing_information.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">{t("missingInfo")}</p>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground">
            {evidence.missing_information.map((item) => (
              <li key={item}>{evidenceText(item)}</li>
            ))}
          </ul>
        </m.div>
      )}

      {dossier && dossier.findings.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1.5">
          <p className="text-xs font-medium text-muted-foreground">
            {t("dossierFindings")}
          </p>
          <ul className="space-y-1.5 text-xs">
            {dossier.findings.map((finding) => (
              <li key={finding.id} className="border bg-secondary/25 p-2.5">
                <p>{evidenceText(finding.statement)}</p>
              </li>
            ))}
          </ul>
        </m.div>
      )}

      {dossier && dossier.recommended_checks.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">
            {t("recommendedChecks")}
          </p>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground">
            {dossier.recommended_checks.map((item) => (
              <li key={item}>{evidenceText(item)}</li>
            ))}
          </ul>
        </m.div>
      )}

      {dossier && dossier.limitations.length > 0 && (
        <m.div variants={itemVariants} className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">{t("limitations")}</p>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-muted-foreground">
            {dossier.limitations.map((item) => (
              <li key={item}>{evidenceText(item)}</li>
            ))}
          </ul>
        </m.div>
      )}
    </>
  );
}
