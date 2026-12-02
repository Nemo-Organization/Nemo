"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { FormField } from "@/components/shared/forms/form-field";
import { NativeSelect } from "@/components/shared/forms/native-select";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { RestrictionActionDto } from "../../types";

export function RestrictionCreateForm({
  isMutating,
  onCreate,
}: {
  isMutating: boolean;
  onCreate: (action: RestrictionActionDto, reason: string) => Promise<boolean>;
}) {
  const t = useTranslations("operator.decision");
  const [level, setLevel] = useState<RestrictionActionDto>("WARN");
  const [reason, setReason] = useState("");
  const [reasonMissing, setReasonMissing] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!reason.trim()) {
      setReasonMissing(true);
      return;
    }
    const ok = await onCreate(level, reason.trim());
    if (ok) {
      setReason("");
      setReasonMissing(false);
    }
  };

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
      <FormField htmlFor="restriction-level" label={t("level")}>
        <NativeSelect
          id="restriction-level"
          value={level}
          disabled={isMutating}
          onChange={(e) => setLevel(e.target.value as RestrictionActionDto)}
        >
          <option value="WARN">{t("warn")}</option>
          <option value="HOLD">{t("hold")}</option>
        </NativeSelect>
      </FormField>

      <FormField
        htmlFor="restriction-reason"
        label={t("reason")}
        error={reasonMissing ? t("reasonRequired") : undefined}
      >
        <Textarea
          id="restriction-reason"
          rows={3}
          value={reason}
          disabled={isMutating}
          onChange={(e) => {
            setReason(e.target.value);
            if (reasonMissing) setReasonMissing(false);
          }}
          placeholder={t("reasonPlaceholder")}
          aria-invalid={reasonMissing}
          className="bg-card p-3 text-sm md:text-sm"
        />
      </FormField>

      <Button type="submit" disabled={isMutating} className="w-full sm:w-auto">
        {isMutating ? t("creating") : t("create")}
      </Button>
    </form>
  );
}
