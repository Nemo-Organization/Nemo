"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { FormField } from "@/components/shared/forms/form-field";
import { NativeSelect } from "@/components/shared/forms/native-select";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { formatVnd, shortId } from "@/lib/format";
import type {
  AnalysisDto,
  RecipientDto,
  TransferDto,
} from "../../types/transfer.types";

export function ReportCreateCard({
  recipients,
  transfers,
  evidences,
  evidenceId,
  isSubmitting,
  onEvidenceChange,
  onSubmitReport,
}: {
  recipients: RecipientDto[];
  transfers: TransferDto[];
  evidences: AnalysisDto[];
  evidenceId: string;
  isSubmitting?: boolean;
  onEvidenceChange: (evidenceId: string) => void;
  onSubmitReport: (payload: {
    recipientId: string;
    transferId?: string;
    analysisId?: string;
    narrative: string;
  }) => Promise<boolean>;
}) {
  const t = useTranslations("transfer.reports");
  const tVerdict = useTranslations("transfer.analysis.verdict");
  const locale = useLocale();
  const [recipientId, setRecipientId] = useState("");
  const [transferId, setTransferId] = useState("");
  const [narrative, setNarrative] = useState("");
  const [errors, setErrors] = useState<{
    recipient?: boolean;
    narrative?: boolean;
  }>({});

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const nextErrors = {
      recipient: !recipientId,
      narrative: !narrative.trim(),
    };
    setErrors(nextErrors);
    if (nextErrors.recipient || nextErrors.narrative) return;

    const ok = await onSubmitReport({
      recipientId,
      transferId: transferId || undefined,
      analysisId: evidenceId || undefined,
      narrative: narrative.trim(),
    });
    if (ok) {
      setRecipientId("");
      setTransferId("");
      setNarrative("");
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("createTitle")}</CardTitle>
        <CardDescription>{t("createDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <FormField
            htmlFor="report-recipient"
            label={t("recipient")}
            error={errors.recipient ? t("errors.recipient") : undefined}
          >
            <NativeSelect
              id="report-recipient"
              value={recipientId}
              disabled={isSubmitting}
              onChange={(e) => {
                setRecipientId(e.target.value);
                if (errors.recipient) setErrors((prev) => ({ ...prev, recipient: false }));
              }}
              aria-invalid={errors.recipient}
            >
              <option value="">{t("recipientPlaceholder")}</option>
              {recipients.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.display_name} - {r.bank_code} {r.masked_identifier}
                </option>
              ))}
            </NativeSelect>
          </FormField>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField htmlFor="report-transfer" label={t("transfer")}>
              <NativeSelect
                id="report-transfer"
                value={transferId}
                disabled={isSubmitting}
                onChange={(e) => setTransferId(e.target.value)}
              >
                <option value="">{t("noTransfer")}</option>
                {transfers.map((tr) => (
                  <option key={tr.id} value={tr.id}>
                    {tr.recipient.display_name} - {formatVnd(tr.amount_vnd, locale)}
                  </option>
                ))}
              </NativeSelect>
            </FormField>

            <FormField htmlFor="report-evidence" label={t("evidence")}>
              <NativeSelect
                id="report-evidence"
                value={evidenceId}
                disabled={isSubmitting}
                onChange={(e) => onEvidenceChange(e.target.value)}
              >
                <option value="">{t("noEvidence")}</option>
                {evidences.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {shortId(ev.id)} - {tVerdict(ev.finding)}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
          </div>

          <FormField
            htmlFor="report-description"
            label={t("descriptionLabel")}
            error={errors.narrative ? t("errors.description") : undefined}
          >
            <Textarea
              id="report-description"
              rows={4}
              value={narrative}
              disabled={isSubmitting}
              onChange={(e) => {
                setNarrative(e.target.value);
                if (errors.narrative) setErrors((prev) => ({ ...prev, narrative: false }));
              }}
              placeholder={t("descriptionPlaceholder")}
              aria-invalid={errors.narrative}
              className="bg-card p-3 text-sm md:text-sm"
            />
          </FormField>

          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? t("submitting") : t("submit")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
