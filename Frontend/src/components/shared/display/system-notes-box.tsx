"use client";

import { useTranslations } from "next-intl";
import { InfoIcon } from "@phosphor-icons/react/ssr";

import { cn } from "@/lib/utils";

export type SystemNoteItem = {
  key: string;
  text: string;
  meta?: string;
};

// Dedicated box for fixed server-side safety/system notices so UI-localized
// caveats stay visually separate from LLM-generated prose.
export function SystemNotesBox({
  notes,
  className,
}: {
  notes: readonly SystemNoteItem[];
  className?: string;
}) {
  const t = useTranslations("common.evidenceText");

  if (notes.length === 0) return null;

  return (
    <div
      className={cn(
        "space-y-1.5 border border-brand-sky/45 bg-brand-sky/10 p-3",
        className,
      )}
    >
      <p className="flex items-center gap-1.5 text-xs font-semibold text-primary dark:text-brand-sky">
        <InfoIcon className="size-4 shrink-0 text-brand-sky" aria-hidden />
        {t("systemNotesTitle")}
      </p>
      <ul className="list-disc space-y-1 pl-5 text-xs text-foreground [overflow-wrap:anywhere]">
        {notes.map((note) => (
          <li key={note.key} className="space-y-0.5">
            <span>{note.text}</span>
            {note.meta && (
              <span className="block font-mono text-[11px] text-muted-foreground">
                {note.meta}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
