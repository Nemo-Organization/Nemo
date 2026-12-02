"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { LockSimpleIcon } from "@phosphor-icons/react/ssr";
import { AnimatePresence, m } from "motion/react";

import { StateBox } from "@/components/shared/feedback/state-box";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { fadeMotion } from "@/lib/ui/motion";
import type {
  OpsRecipientDto,
  RestrictionActionDto,
  RestrictionDto,
} from "../../types";
import { ActiveRestrictionBox } from "./active-restriction-box";
import { RestrictionCreateForm } from "./restriction-create-form";
import { RestrictionHistoryList } from "./restriction-history-list";

export function RecipientRestrictionCard({
  recipient,
  restriction,
  history,
  canCreate,
  createLockedHint,
  isMutating = false,
  onCreate,
  onRevoke,
}: {
  recipient: OpsRecipientDto;
  restriction: RestrictionDto | null;
  history: RestrictionDto[];
  canCreate: boolean;
  createLockedHint?: string;
  isMutating?: boolean;
  onCreate: (action: RestrictionActionDto, reason: string) => Promise<boolean>;
  onRevoke: (restrictionId: string, reason: string) => Promise<boolean>;
}) {
  const t = useTranslations("operator.decision");
  const [revokingOpen, setRevokingOpen] = useState(false);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{t("title")}</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-0.5 border p-4">
          <p className="text-xs text-muted-foreground">{t("recipient")}</p>
          <p className="text-sm font-semibold">{recipient.display_name}</p>
          <p className="font-mono text-xs text-muted-foreground">
            {recipient.bank_code} - {recipient.masked_identifier}
          </p>
        </div>

        <AnimatePresence mode="wait" initial={false}>
          {restriction ? (
            <m.div key={restriction.id} {...fadeMotion} className="space-y-3">
              <ActiveRestrictionBox
                restriction={restriction}
                revokingOpen={revokingOpen}
                isMutating={isMutating}
                onCloseRevoke={() => setRevokingOpen(false)}
                onConfirmRevoke={onRevoke}
              />
              {!revokingOpen && (
                <Button
                  variant="outline"
                  disabled={isMutating}
                  className="w-full text-destructive hover:text-destructive sm:w-auto"
                  onClick={() => setRevokingOpen(true)}
                >
                  {t("revoke")}
                </Button>
              )}
            </m.div>
          ) : (
            <m.div key="create" {...fadeMotion} className="space-y-4">
              <p className="text-sm text-muted-foreground">{t("none")}</p>
              {canCreate ? (
                <RestrictionCreateForm isMutating={isMutating} onCreate={onCreate} />
              ) : (
                <StateBox
                  icon={LockSimpleIcon}
                  title={createLockedHint ?? t("lockedNeedResolved")}
                />
              )}
            </m.div>
          )}
        </AnimatePresence>

        <RestrictionHistoryList history={history} />

        <p className="text-xs text-muted-foreground">{t("footnote")}</p>
      </CardContent>
    </Card>
  );
}
