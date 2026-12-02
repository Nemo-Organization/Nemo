"use client";

import { useTranslations } from "next-intl";
import { AnimatePresence } from "motion/react";

import { Collapse } from "@/components/motion/collapse";
import { Button } from "@/components/ui/button";
import { CardFooter } from "@/components/ui/card";
import type { RiskAssessmentDto, TransferDto } from "../../types/transfer.types";

export function RiskActionFooter({
  transfer,
  assessment,
  isBusy,
  needsAck,
  acknowledged,
  onReassess,
  onConfirm,
  onCancel,
  onReset,
}: {
  transfer: TransferDto;
  assessment: RiskAssessmentDto;
  isBusy: boolean;
  needsAck: boolean;
  acknowledged: boolean;
  onReassess: () => void;
  onConfirm: (acknowledgedAssessmentId?: string) => void;
  onCancel: () => void;
  onReset: () => void;
}) {
  const t = useTranslations("transfer.risk");

  return (
    <AnimatePresence initial={false}>
      {transfer.status === "DRAFT" && (
        <Collapse key="draft-footer">
          <CardFooter className="flex-wrap gap-2 border-t pt-4">
            <Button variant="outline" disabled={isBusy} onClick={onReassess}>
              {t("reassess")}
            </Button>
            <Button variant="outline" disabled={isBusy} onClick={onCancel}>
              {t("cancel")}
            </Button>
            <Button
              disabled={isBusy || (needsAck && !acknowledged)}
              onClick={() => onConfirm(needsAck ? assessment.id : undefined)}
            >
              {isBusy
                ? t("confirming")
                : assessment.decision === "HOLD"
                  ? t("confirmHold")
                  : t("continue")}
            </Button>
          </CardFooter>
        </Collapse>
      )}

      {transfer.status === "RISK_HELD" && (
        <Collapse key="held-footer">
          <CardFooter className="flex-wrap gap-2 border-t pt-4">
            <Button variant="outline" disabled={isBusy} onClick={onReassess}>
              {t("reassess")}
            </Button>
            <Button variant="outline" disabled={isBusy} onClick={onCancel}>
              {t("cancelHold")}
            </Button>
            <Button variant="ghost" disabled={isBusy} onClick={onReset}>
              {t("newTransfer")}
            </Button>
          </CardFooter>
        </Collapse>
      )}

      {transfer.status === "READY" && (
        <Collapse key="ready-footer">
          <CardFooter className="flex-wrap gap-2 border-t pt-4">
            <Button variant="outline" disabled={isBusy} onClick={onReassess}>
              {t("reassess")}
            </Button>
            <Button variant="outline" disabled={isBusy} onClick={onCancel}>
              {t("cancel")}
            </Button>
            <Button
              disabled={isBusy || (needsAck && !acknowledged)}
              onClick={() => onConfirm(needsAck ? assessment.id : undefined)}
            >
              {isBusy ? t("confirming") : t("continue")}
            </Button>
          </CardFooter>
        </Collapse>
      )}
    </AnimatePresence>
  );
}
