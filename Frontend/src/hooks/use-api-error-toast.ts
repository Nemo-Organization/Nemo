"use client";

import { useCallback } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { extractApiError } from "@/lib/api/client";

// Surfaces API error messages in a toast with localized fallback.
export function useApiErrorToast() {
  const tCommon = useTranslations("common");

  return useCallback(
    (error: unknown) => {
      const apiErr = extractApiError(error);
      toast.error(apiErr?.message ?? tCommon("states.errorDescription"));
    },
    [tCommon],
  );
}
