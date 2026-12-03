"use client";

import { Suspense } from "react";
import Image from "next/image";
import { useLocale, useTranslations } from "next-intl";
import {
  ShieldCheckIcon,
  SignInIcon,
  SignOutIcon,
  UserIcon,
} from "@phosphor-icons/react/ssr";

import { ThemeToggle } from "@/components/shared/theme/theme-toggle";
import { Button, buttonVariants } from "@/components/ui/button";
import { ROUTES } from "@/config/routes";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useCurrentSession, useSignOut } from "@/hooks/use-session";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";
import { cn } from "@/lib/utils";
import { AppTopbarNav } from "./app-topbar-nav";

export function AppTopbar() {
  const t = useTranslations("common.navigation");
  const pathname = usePathname();
  const locale = useLocale();
  const router = useRouter();
  const session = useCurrentSession();
  const signOut = useSignOut();
  const notifyError = useApiErrorToast();

  const actor = session.data?.actor ?? null;
  const onSignInPage = pathname === ROUTES.signIn;

  return (
    <header className="sticky top-0 z-40 border-b bg-card/95 shadow-2xs backdrop-blur-xs supports-backdrop-filter:bg-card/85">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-2 px-4 sm:gap-4 sm:px-8">
        <div className="flex min-w-0 items-center gap-3 xl:gap-5">
          <Link
            href={ROUTES.home}
            aria-label={t("home")}
            className="flex shrink-0 items-center gap-2 transition-opacity hover:opacity-80"
          >
            <Image
              src="/icon.png"
              alt=""
              width={24}
              height={24}
              className="size-6 object-contain dark:invert"
            />
            <span className="hidden text-sm font-semibold tracking-tight text-foreground min-[375px]:inline">
              Nemo
            </span>
          </Link>

          {actor && (
            <Suspense fallback={null}>
              <AppTopbarNav role={actor.role} variant="inline" />
            </Suspense>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          {actor ? (
            <div className="flex min-w-0 items-center gap-2">
              <div className="hidden max-w-52 items-center gap-1.5 border border-brand-sky/40 bg-secondary/60 px-2.5 py-1 text-xs sm:inline-flex">
                {actor.role === "OPERATOR" ? (
                  <ShieldCheckIcon className="size-3.5 shrink-0 text-brand-sky" aria-hidden />
                ) : (
                  <UserIcon className="size-3.5 shrink-0 text-brand-sky" aria-hidden />
                )}
                <span
                  className="min-w-0 truncate font-medium text-foreground"
                  title={actor.display_name}
                >
                  {actor.display_name}
                </span>
                <span className="hidden shrink-0 whitespace-nowrap text-muted-foreground lg:inline">
                  ({t(`roles.${actor.role}`)})
                </span>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void signOut.mutateAsync().catch(notifyError)}
                disabled={signOut.isPending}
                className="h-9 gap-1.5 px-2.5 text-xs sm:h-8"
              >
                <SignOutIcon className="size-3.5" aria-hidden />
                <span className="sr-only min-[375px]:not-sr-only">{t("signOut")}</span>
              </Button>
            </div>
          ) : (
            !session.isPending &&
            !onSignInPage && (
              <Link
                href={ROUTES.signIn}
                className={cn(
                  buttonVariants({ variant: "brand", size: "sm" }),
                  "h-9 gap-1.5 px-3 text-xs sm:h-8",
                )}
              >
                <SignInIcon className="size-3.5" aria-hidden />
                <span>{t("signIn")}</span>
              </Link>
            )
          )}

          <ThemeToggle />

          <div
            className="flex shrink-0 items-center border border-border bg-background"
            role="group"
            aria-label={t("language")}
          >
            {routing.locales.map((targetLocale) => {
              const selected = locale === targetLocale;
              return (
                <button
                  key={targetLocale}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => {
                    if (selected) return;
                    const query = Object.fromEntries(new URLSearchParams(window.location.search));
                    router.replace({ pathname, query }, { locale: targetLocale });
                  }}
                  className={cn(
                    "min-h-8 px-2 py-1 text-xs font-medium uppercase transition-colors",
                    selected
                      ? "bg-brand-yellow font-semibold text-brand-navy"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {targetLocale}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {actor && (
        <div className="border-t border-border/70 bg-secondary/35 sm:hidden">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-4 py-1.5 text-xs">
            <div className="flex min-w-0 items-center gap-1.5">
              {actor.role === "OPERATOR" ? (
                <ShieldCheckIcon className="size-3.5 shrink-0 text-brand-sky" aria-hidden />
              ) : (
                <UserIcon className="size-3.5 shrink-0 text-brand-sky" aria-hidden />
              )}
              <span
                className="min-w-0 truncate font-medium text-foreground"
                title={actor.display_name}
              >
                {actor.display_name}
              </span>
            </div>
            <span className="shrink-0 whitespace-nowrap text-muted-foreground">
              {t(`roles.${actor.role}`)}
            </span>
          </div>
        </div>
      )}

      {actor && (
        <Suspense fallback={null}>
          <AppTopbarNav role={actor.role} variant="subbar" />
        </Suspense>
      )}
    </header>
  );
}
