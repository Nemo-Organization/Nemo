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
import { Input } from "@/components/ui/input";
import { formatVnd } from "@/lib/format";
import { cn } from "@/lib/utils";
import { QUICK_TRANSFER_AMOUNTS } from "../../constants/transfer.constants";
import type { RecipientDto } from "../../types/transfer.types";

export function TransferForm({
  recipients,
  recipientId,
  amount,
  availableBalance,
  disabled,
  isSubmitting,
  onRecipientChange,
  onAmountChange,
  onSubmit,
}: {
  recipients: RecipientDto[];
  recipientId: string;
  amount: string;
  availableBalance: number;
  disabled?: boolean;
  isSubmitting?: boolean;
  onRecipientChange: (id: string) => void;
  onAmountChange: (amount: string) => void;
  onSubmit: (value: { recipientId: string; amount: number }) => void;
}) {
  const t = useTranslations("transfer.form");
  const locale = useLocale();
  const [errors, setErrors] = useState<{
    recipient?: boolean;
    amount?: "amount" | "insufficient";
  }>({});

  const isLocked = Boolean(disabled || isSubmitting);

  const selectRecipient = (id: string) => {
    onRecipientChange(id);
    if (errors.recipient) setErrors((prev) => ({ ...prev, recipient: false }));
  };

  const updateAmount = (raw: string) => {
    onAmountChange(raw);
    if (errors.amount) setErrors((prev) => ({ ...prev, amount: undefined }));
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const value = Number(amount);
    // VND: positive integer only.
    const invalidAmount =
      !/^\d+$/.test(amount) || !Number.isSafeInteger(value) || value <= 0;
    const nextErrors: typeof errors = {
      recipient: !recipientId,
      amount: invalidAmount
        ? "amount"
        : value > availableBalance
          ? "insufficient"
          : undefined,
    };
    setErrors(nextErrors);
    if (nextErrors.recipient || nextErrors.amount) return;
    onSubmit({ recipientId, amount: value });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div className="space-y-2">
            <p className="text-xs font-medium text-muted-foreground">
              {t("quickRecipients")}
            </p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {recipients.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  disabled={isLocked}
                  onClick={() => selectRecipient(r.id)}
                  className={cn(
                    "flex min-w-0 flex-col items-start gap-1 border p-2.5 text-left transition-colors disabled:opacity-50",
                    recipientId === r.id
                      ? "border-brand-sky border-l-4 border-l-brand-yellow bg-secondary/80"
                      : "border-border bg-card hover:bg-accent/50",
                  )}
                >
                  <span className="w-full truncate text-xs font-medium text-foreground">
                    {r.display_name}
                  </span>
                  <span className="w-full truncate text-[11px] tabular-nums text-muted-foreground">
                    {r.bank_code} - {r.masked_identifier}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <FormField
            htmlFor="recipient"
            label={t("recipient")}
            error={errors.recipient ? t("errors.recipient") : undefined}
          >
            <NativeSelect
              id="recipient"
              value={recipientId}
              onChange={(e) => selectRecipient(e.target.value)}
              aria-invalid={errors.recipient}
              disabled={isLocked}
            >
              <option value="">{t("recipientPlaceholder")}</option>
              {recipients.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.display_name} - {r.bank_code} {r.masked_identifier}
                </option>
              ))}
            </NativeSelect>
          </FormField>

          <FormField
            htmlFor="amount"
            label={t("amount")}
            hint={t("amountHint")}
            error={errors.amount ? t(`errors.${errors.amount}`) : undefined}
          >
            <Input
              id="amount"
              inputMode="numeric"
              placeholder="500000"
              value={amount}
              onChange={(e) => updateAmount(e.target.value.trim())}
              aria-invalid={Boolean(errors.amount)}
              disabled={isLocked}
            />
            <div className="flex flex-wrap gap-1.5 pt-0.5" aria-label={t("quickAmounts")}>
              {QUICK_TRANSFER_AMOUNTS.map((preset) => (
                <Button
                  key={preset}
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={isLocked}
                  onClick={() => updateAmount(String(preset))}
                  className="h-8 px-2.5 text-xs tabular-nums sm:h-7 sm:px-2"
                >
                  {formatVnd(preset, locale)}
                </Button>
              ))}
            </div>
          </FormField>

          <Button type="submit" disabled={isLocked} className="w-full sm:w-auto">
            {isSubmitting ? t("submitting") : t("submit")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
