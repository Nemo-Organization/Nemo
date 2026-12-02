"use client";

import { useTranslations } from "next-intl";
import {
  CheckCircleIcon,
  ShieldCheckIcon,
  UserIcon,
} from "@phosphor-icons/react/ssr";

import type { ActorDto } from "@/lib/api/types";
import { cn } from "@/lib/utils";

export function ActorOptionCard({
  actor,
  selected,
  disabled,
  onSelect,
}: {
  actor: ActorDto;
  selected: boolean;
  disabled?: boolean;
  onSelect: () => void;
}) {
  const t = useTranslations("auth.signIn");
  const isOperator = actor.role === "OPERATOR";
  const Icon = isOperator ? ShieldCheckIcon : UserIcon;

  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onSelect}
      aria-pressed={selected}
      className={cn(
        "flex min-h-14 w-full items-center justify-between gap-3 border p-3 text-left transition-colors outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50",
        selected
          ? "border-brand-sky border-l-4 border-l-brand-yellow bg-secondary/80"
          : "border-border bg-card hover:bg-accent/50",
      )}
    >
      <div className="flex min-w-0 items-center gap-3">
        <span
          className={cn(
            "flex size-9 shrink-0 items-center justify-center border",
            selected
              ? "border-brand-sky/60 bg-brand-sky/20 text-primary dark:text-brand-sky"
              : "border-border bg-secondary/50 text-muted-foreground",
          )}
        >
          <Icon className="size-4" weight="duotone" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-foreground">
            {actor.display_name}
          </p>
          <p className="truncate text-xs text-muted-foreground">
            {t(`roleHint.${actor.role}`)}
          </p>
        </div>
      </div>

      {selected && (
        <CheckCircleIcon
          className="size-5 shrink-0 text-primary"
          weight="fill"
          aria-hidden
        />
      )}
    </button>
  );
}
