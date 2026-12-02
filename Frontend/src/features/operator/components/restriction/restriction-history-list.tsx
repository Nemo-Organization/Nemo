"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { AnimatePresence } from "motion/react";

import { Collapse } from "@/components/motion/collapse";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useDateTimeFormatter } from "@/hooks/use-date-formatter";
import { shortId } from "@/lib/format";
import { TONE_TEXT } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";
import type { RestrictionDto } from "../../types";

export function RestrictionHistoryList({ history }: { history: RestrictionDto[] }) {
  const t = useTranslations("operator.decision");
  const formatDateTime = useDateTimeFormatter();
  const [open, setOpen] = useState(false);

  if (history.length === 0) return null;

  return (
    <div>
      <Button
        variant="ghost"
        className="text-primary hover:text-primary"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        {open ? t("hideHistory") : t("history", { count: history.length })}
      </Button>

      <AnimatePresence initial={false}>
        {open && (
          <Collapse key="history">
            <ul className="mt-3 divide-y border">
              {history.map((entry) => (
                <li key={entry.id} className="space-y-1 px-4 py-2.5 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          "font-mono text-xs font-semibold",
                          TONE_TEXT[entry.action === "HOLD" ? "danger" : "warn"],
                        )}
                      >
                        {t(`actionLabel.${entry.action}`)}
                      </span>
                      <Badge variant="secondary" className="text-[11px]">
                        {t(`historyStatus.${entry.status}`)}
                      </Badge>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {formatDateTime(entry.created_at)}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground [overflow-wrap:anywhere]">
                    {entry.created_by_name ?? shortId(entry.created_by)}: {entry.reason}
                  </p>
                  {entry.revoked_at && (
                    <p className="text-xs text-muted-foreground [overflow-wrap:anywhere]">
                      {t("revokedLine", {
                        by:
                          entry.revoked_by_name ??
                          (entry.revoked_by ? shortId(entry.revoked_by) : "OPS"),
                        reason: entry.revocation_reason ?? "-",
                      })}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          </Collapse>
        )}
      </AnimatePresence>
    </div>
  );
}
