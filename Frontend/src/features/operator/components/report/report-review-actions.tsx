"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { FormField } from "@/components/shared/forms/form-field";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import type { OpsReportStatusDto } from "../../types";

export type ReviewAction = "IN_REVIEW" | "RESOLVED" | "DISMISSED";

export function ReportReviewActions({
  status,
  isPending,
  onReview,
}: {
  status: OpsReportStatusDto;
  isPending?: boolean;
  onReview: (next: ReviewAction, reason: string) => Promise<boolean>;
}) {
  const t = useTranslations("operator.reports");
  const [open, setOpen] = useState(false);
  // Separate from `open` so title stays during close animation.
  const [action, setAction] = useState<ReviewAction>("RESOLVED");
  const [reason, setReason] = useState("");
  const [reasonMissing, setReasonMissing] = useState(false);

  if (status === "RESOLVED" || status === "DISMISSED") return null;

  const actions: ReviewAction[] =
    status === "RECEIVED"
      ? ["IN_REVIEW", "RESOLVED", "DISMISSED"]
      : ["RESOLVED", "DISMISSED"];

  const openDialog = (next: ReviewAction) => {
    setAction(next);
    setReason("");
    setReasonMissing(false);
    setOpen(true);
  };

  const handleConfirm = async () => {
    if (!reason.trim()) {
      setReasonMissing(true);
      return;
    }
    const ok = await onReview(action, reason.trim());
    if (ok) setOpen(false);
  };

  return (
    <>
      <div className="flex shrink-0 flex-wrap gap-2 lg:justify-end">
        {actions.map((item) => (
          <Button
            key={item}
            variant={item === "RESOLVED" ? "default" : "outline"}
            disabled={isPending}
            onClick={() => openDialog(item)}
          >
            {t(`actions.${item}`)}
          </Button>
        ))}
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold">
              {t(`actions.${action}`)}
            </DialogTitle>
            <DialogDescription>{t("review.description")}</DialogDescription>
          </DialogHeader>

          <FormField
            htmlFor="review-reason"
            label={t("review.reason")}
            hint={t("review.flow")}
            error={reasonMissing ? t("review.reasonRequired") : undefined}
          >
            <Textarea
              id="review-reason"
              rows={4}
              value={reason}
              disabled={isPending}
              onChange={(e) => {
                setReason(e.target.value);
                if (reasonMissing) setReasonMissing(false);
              }}
              placeholder={t("review.reasonPlaceholder")}
              aria-invalid={reasonMissing}
              className="bg-card p-3 text-sm md:text-sm"
            />
          </FormField>

          <DialogFooter>
            <DialogClose render={<Button variant="outline" disabled={isPending} />}>
              {t("review.cancel")}
            </DialogClose>
            <Button disabled={isPending} onClick={() => void handleConfirm()}>
              {isPending ? t("review.submitting") : t(`actions.${action}`)}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
