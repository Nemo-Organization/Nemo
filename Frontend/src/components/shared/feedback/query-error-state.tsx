"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { extractApiError } from "@/lib/api/client";

export function QueryErrorState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const t = useTranslations("common.states");
  const apiError = extractApiError(error);

  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-2 border border-destructive/30 bg-destructive/5 px-4 py-8 text-center"
    >
      <p className="text-sm font-medium">{t("errorTitle")}</p>
      <p className="text-xs text-muted-foreground">
        {apiError ? `${apiError.code}: ${apiError.message}` : t("errorDescription")}
      </p>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          {t("retry")}
        </Button>
      )}
    </div>
  );
}
