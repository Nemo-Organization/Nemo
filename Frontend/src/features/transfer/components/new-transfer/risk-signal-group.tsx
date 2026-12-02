"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/shared/display/status-badge";
import { TONE_BOX, type SemanticTone } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";

export function RiskSignalGroup({
  title,
  signalLabel,
  tone,
  messages,
}: {
  title: string;
  signalLabel: string;
  tone: SemanticTone;
  messages: string[];
}) {
  const t = useTranslations("transfer.risk");

  return (
    <div
      className={cn(
        "space-y-2 border p-3.5",
        tone === "muted" ? "border-border" : TONE_BOX[tone],
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          {title}
        </h3>
        <StatusBadge tone={tone} className="text-[11px]">
          {signalLabel}
        </StatusBadge>
      </div>
      {messages.length ? (
        <ul className="list-disc space-y-1 pl-4 text-sm">
          {messages.map((msg, idx) => (
            <li key={`${idx}-${msg}`}>{msg}</li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">{t("none")}</p>
      )}
    </div>
  );
}
