"use client";

import { useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { SparkleIcon, UploadSimpleIcon, XIcon } from "@phosphor-icons/react/ssr";

import { FormField } from "@/components/shared/forms/form-field";
import { NativeSelect } from "@/components/shared/forms/native-select";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { formatVnd } from "@/lib/format";
import {
  ALLOWED_EVIDENCE_TYPES,
  MAX_EVIDENCE_BYTES,
} from "../../constants/transfer.constants";
import type { OrderDto, TransferDto } from "../../types/transfer.types";

export function MessageCheckForm({
  transfers,
  orders,
  file,
  text,
  transferId,
  orderId,
  isPending,
  onFileChange,
  onTextChange,
  onTransferChange,
  onOrderChange,
  onAnalyze,
}: {
  transfers: TransferDto[];
  orders: OrderDto[];
  file: File | null;
  text: string;
  transferId: string;
  orderId: string;
  isPending?: boolean;
  onFileChange: (file: File | null) => void;
  onTextChange: (text: string) => void;
  onTransferChange: (transferId: string) => void;
  onOrderChange: (orderId: string) => void;
  onAnalyze: (payload: {
    image?: File;
    text?: string;
    transferId?: string;
    orderId?: string;
  }) => void;
}) {
  const t = useTranslations("transfer.screenshot");
  const tHistory = useTranslations("transfer.history");
  const locale = useLocale();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState<"fileType" | "fileSize" | null>(null);

  const canAnalyze = (Boolean(file) || text.trim().length > 0) && !fileError && !isPending;

  const handleClearFile = () => {
    onFileChange(null);
    setFileError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleFileSelect = (next: File | null) => {
    if (!next) {
      handleClearFile();
      return;
    }
    if (
      !ALLOWED_EVIDENCE_TYPES.includes(
        next.type as (typeof ALLOWED_EVIDENCE_TYPES)[number],
      )
    ) {
      setFileError("fileType");
      onFileChange(null);
      return;
    }
    if (next.size > MAX_EVIDENCE_BYTES) {
      setFileError("fileSize");
      onFileChange(null);
      return;
    }
    setFileError(null);
    onFileChange(next);
  };

  const handleAnalyze = () => {
    if (!canAnalyze) return;
    onAnalyze({
      image: file ?? undefined,
      text: text.trim() || undefined,
      transferId: transferId || undefined,
      orderId: orderId || undefined,
    });
  };

  return (
    <Card className="lg:max-h-[calc(100dvh-9.5rem)] xl:max-h-[calc(100dvh-6.5rem)]">
      <CardHeader className="shrink-0">
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="min-h-0 flex-1 space-y-4 lg:overflow-y-auto lg:pb-1">
        <FormField
          htmlFor="shot-file"
          label={t("upload")}
          error={fileError ? t(`errors.${fileError}`) : undefined}
        >
          <div className="flex flex-col gap-2 border border-dashed border-input bg-secondary/25 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
                <UploadSimpleIcon className="size-4 shrink-0" aria-hidden />
                <span className="truncate">{file ? file.name : t("uploadHint")}</span>
              </div>
              {file && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={isPending}
                  onClick={handleClearFile}
                  aria-label={t("removeFile")}
                  className="h-7 px-2"
                >
                  <XIcon className="size-3.5" aria-hidden />
                </Button>
              )}
            </div>
            <input
              ref={fileInputRef}
              id="shot-file"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              disabled={isPending}
              onChange={(e) => handleFileSelect(e.target.files?.[0] ?? null)}
              className="block w-full text-xs text-muted-foreground file:mr-3 file:border file:border-border file:bg-card file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-foreground hover:file:bg-accent/50"
            />
          </div>
        </FormField>

        <FormField htmlFor="shot-text" label={t("text")}>
          <Textarea
            id="shot-text"
            rows={4}
            value={text}
            disabled={isPending}
            onChange={(e) => onTextChange(e.target.value)}
            placeholder={t("textPlaceholder")}
            className="max-h-56 overflow-y-auto bg-card p-3 text-sm md:text-sm"
          />
        </FormField>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          <FormField htmlFor="shot-transfer" label={t("linkTransfer")}>
            <NativeSelect
              id="shot-transfer"
              value={transferId}
              disabled={isPending}
              onChange={(e) => onTransferChange(e.target.value)}
            >
              <option value="">{t("none")}</option>
              {transfers.map((tr) => (
                <option key={tr.id} value={tr.id}>
                  {tr.recipient.display_name} - {formatVnd(tr.amount_vnd, locale)} (
                  {tHistory(`status.${tr.status}`)})
                </option>
              ))}
            </NativeSelect>
          </FormField>

          <FormField htmlFor="shot-order" label={t("linkOrder")}>
            <NativeSelect
              id="shot-order"
              value={orderId}
              disabled={isPending}
              onChange={(e) => onOrderChange(e.target.value)}
            >
              <option value="">{t("none")}</option>
              {orders.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.order_reference} - {o.merchant_name} (
                  {formatVnd(o.original_amount_vnd, locale)})
                </option>
              ))}
            </NativeSelect>
          </FormField>
        </div>
      </CardContent>

      <CardFooter className="shrink-0 border-t pt-4">
        <Button
          variant="brand"
          disabled={!canAnalyze}
          onClick={handleAnalyze}
          className="w-full sm:w-auto"
        >
          <SparkleIcon data-icon="inline-start" weight="fill" aria-hidden />
          {isPending ? t("analyzing") : t("analyze")}
        </Button>
      </CardFooter>
    </Card>
  );
}
