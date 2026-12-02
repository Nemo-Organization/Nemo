"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { FormField } from "@/components/shared/forms/form-field";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import { TONE_BOX, TONE_TEXT } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { RestrictionDto } from "../../types";

export function ActiveRestrictionBox({
  restriction,
  revokingOpen,
  isMutating,
  onCloseRevoke,
  onConfirmRevoke,
}: {
  restriction: RestrictionDto;
  revokingOpen: boolean;
  isMutating: boolean;
  onCloseRevoke: () => void;
  onConfirmRevoke: (restrictionId: string, reason: string) => Promise<boolean>;
}) {
  const t = useTranslations("operator.decision");
  const formatDateTime = useDateTimeFormatter();
  const [revokeReason, setRevokeReason] = useState("");
  const [revokeMissing, setRevokeMissing] = useState(false);

  const tone = restriction.action === "HOLD" ? "danger" : "warn";
  const formatDate = (iso: string) => formatDateTime(iso, { dateStyle: "medium" });

  const handleConfirm = async () => {
    if (!revokeReason.trim()) {
      setRevokeMissing(true);
      return;
    }
    const ok = await onConfirmRevoke(restriction.id, revokeReason.trim());
    if (ok) {
      setRevokeReason("");
      setRevokeMissing(false);
      onCloseRevoke();
    }
  };

  return (
    <div className={cn("space-y-2 border p-4 text-sm", TONE_BOX[tone])}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">{t("active")}</p>
        <span className={cn("font-mono text-xs font-semibold", TONE_TEXT[tone])}>
          {t(`actionLabel.${restriction.action}`)} ({t(`historyStatus.${restriction.status}`)})
        </span>
      </div>
      <p className="text-xs text-muted-foreground">
        {[
          t("metaCreated", {
            createdAt: formatDate(restriction.created_at),
            by: restriction.created_by_name ?? shortId(restriction.created_by),
          }),
          restriction.evidence_report_ids.length > 0 &&
            t("metaEvidence", {
              evidence: restriction.evidence_report_ids.map(shortId).join(", "),
            }),
          t("metaExpires", { expiresAt: formatDate(restriction.expires_at) }),
        ]
          .filter(Boolean)
          .join(" | ")}
      </p>
      <p className="[overflow-wrap:anywhere]">{t("reasonLine", { reason: restriction.reason })}</p>

      {revokingOpen && (
        <div className="space-y-2 border-t pt-3">
          <FormField
            htmlFor="revoke-reason"
            label={t("revokeReason")}
            error={revokeMissing ? t("reasonRequired") : undefined}
          >
            <Textarea
              id="revoke-reason"
              rows={2}
              value={revokeReason}
              disabled={isMutating}
              onChange={(e) => {
                setRevokeReason(e.target.value);
                if (revokeMissing) setRevokeMissing(false);
              }}
              placeholder={t("revokeReasonPlaceholder")}
              aria-invalid={revokeMissing}
              className="bg-card p-2.5 text-sm md:text-sm"
            />
          </FormField>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={isMutating}
              onClick={() => {
                setRevokeMissing(false);
                onCloseRevoke();
              }}
            >
              {t("cancel")}
            </Button>
            <Button
              size="sm"
              variant="destructive"
              disabled={isMutating}
              onClick={() => void handleConfirm()}
            >
              {isMutating ? t("revoking") : t("confirmRevoke")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
