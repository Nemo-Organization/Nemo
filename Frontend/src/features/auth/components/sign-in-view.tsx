"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import {
  ArrowRightIcon,
  EyeIcon,
  EyeSlashIcon,
  LockSimpleIcon,
  SignInIcon,
  UserIcon,
} from "@phosphor-icons/react/ssr";

import { PageContainer } from "@/components/layout/page-container";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { roleHomeRoute } from "@/config/routes";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useCurrentSession } from "@/hooks/use-session";
import { useRouter } from "@/i18n/navigation";
import { extractApiError } from "@/lib/api/client";
import { readDemoMeta } from "@/lib/api/session";
import type { ActorDto, DemoScenarioDto } from "@/lib/api/types";
import {
  useAuthModeQuery,
  useJudgeSignInMutation,
  useSignInActorsQuery,
  useSignInMutation,
} from "../hooks/use-sign-in";
import { ActorOptionCard } from "./actor-option-card";

const SCENARIOS = ["MAIN_REFUND", "FALSE_POSITIVE", "INSUFFICIENT_EVIDENCE"] as const;

export function SignInView() {
  const t = useTranslations("auth.signIn");
  const app = useTranslations("common.app");
  const router = useRouter();
  const notifyError = useApiErrorToast();

  const session = useCurrentSession();
  const signedInActor = session.data?.actor ?? null;

  const authModeQuery = useAuthModeQuery();
  const actorsQuery = useSignInActorsQuery(
    authModeQuery.data?.mode === "demo" && !session.isPending && !signedInActor,
  );
  const signInMutation = useSignInMutation();
  const judgeSignInMutation = useJudgeSignInMutation();

  const [pickedActorId, setPickedActorId] = useState<string | null>(null);
  const [pickedScenario, setPickedScenario] = useState<DemoScenarioDto | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [credentialError, setCredentialError] = useState<string | null>(null);
  const usernameInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (signedInActor) {
      router.replace(roleHomeRoute(signedInActor.role));
    }
  }, [router, signedInActor]);

  if (session.isPending || signedInActor) {
    return (
      <PageContainer className="py-10">
        <div className="mx-auto max-w-lg space-y-4" aria-busy="true">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="h-72 w-full" />
        </div>
      </PageContainer>
    );
  }

  const actors = actorsQuery.data ?? [];
  const currentScenario = readDemoMeta()?.scenario ?? "MAIN_REFUND";
  const scenario = pickedScenario ?? currentScenario;
  const customers = actors.filter((a) => a.role === "CUSTOMER");
  const operators = actors.filter((a) => a.role === "OPERATOR");
  const selectedActor: ActorDto | null =
    actors.find((a) => a.id === pickedActorId) ?? customers[0] ?? actors[0] ?? null;

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedActor) return;
    try {
      const me = await signInMutation.mutateAsync({ actor: selectedActor, scenario });
      router.replace(roleHomeRoute(me.actor.role));
    } catch (error) {
      notifyError(error);
    }
  };

  const handleJudgeSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setCredentialError(null);
    try {
      const me = await judgeSignInMutation.mutateAsync({ username, password });
      router.replace(roleHomeRoute(me.actor.role));
    } catch (error) {
      const apiError = extractApiError(error);
      if (apiError?.code === "INVALID_CREDENTIALS") {
        setCredentialError(t("invalidCredentials"));
        usernameInput.current?.focus();
      } else if (apiError?.code === "LOGIN_RATE_LIMITED") {
        setCredentialError(t("rateLimited"));
        usernameInput.current?.focus();
      } else {
        notifyError(error);
      }
    }
  };

  if (authModeQuery.data?.mode === "judge") {
    return (
      <PageContainer className="py-4 sm:py-12 lg:py-18">
        <div className="mx-auto grid max-w-sm gap-6 md:max-w-4xl md:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] md:items-center md:gap-12 lg:gap-20">
          <div className="flex items-center gap-3 px-1 md:block md:px-0">
            <div className="grid size-10 shrink-0 place-items-center rounded-[0.5rem] border border-primary/15 bg-primary/8 md:mb-6 md:size-15">
              <Image
                src="/icon.png"
                alt=""
                width={32}
                height={32}
                loading="eager"
                className="size-6 object-contain dark:invert md:size-9"
              />
            </div>
            <div>
              <p className="text-lg font-semibold leading-none tracking-tight md:text-[3.25rem] lg:text-[3.75rem]">
                {app("name")}
              </p>
              <p className="mt-4 hidden max-w-[29ch] text-base leading-relaxed text-muted-foreground md:block">
                {app("description")}
              </p>
            </div>
          </div>

          <section
            aria-labelledby="judge-sign-in-title"
            className="rounded-[0.625rem] border border-border bg-card p-5 shadow-[0_12px_32px_-26px_var(--foreground)] sm:p-8"
          >
            <h1 id="judge-sign-in-title" className="text-2xl font-semibold tracking-tight sm:text-3xl">
              {t("submit")}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {t("judgeDescription")}
            </p>

            <form onSubmit={(event) => void handleJudgeSubmit(event)} className="mt-7 space-y-5">
              <div className="space-y-2">
                <label htmlFor="judge-username" className="block text-sm font-medium">
                  {t("username")}
                </label>
                <div className="relative">
                  <UserIcon
                    aria-hidden
                    className="pointer-events-none absolute inset-y-0 start-4 my-auto size-4 text-muted-foreground"
                  />
                  <Input
                    ref={usernameInput}
                    id="judge-username"
                    name="username"
                    type="text"
                    autoComplete="username"
                    autoCapitalize="none"
                    spellCheck={false}
                    maxLength={64}
                    required
                    value={username}
                    disabled={judgeSignInMutation.isPending}
                    aria-invalid={Boolean(credentialError)}
                    aria-describedby={credentialError ? "judge-credential-error" : undefined}
                    onChange={(event) => setUsername(event.target.value)}
                    className="h-12 rounded-[0.375rem] ps-11 pe-3 text-base md:text-sm"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label htmlFor="judge-password" className="block text-sm font-medium">
                  {t("password")}
                </label>
                <div className="relative">
                  <LockSimpleIcon
                    aria-hidden
                    className="pointer-events-none absolute inset-y-0 start-4 my-auto size-4 text-muted-foreground"
                  />
                  <Input
                    id="judge-password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    maxLength={128}
                    required
                    value={password}
                    disabled={judgeSignInMutation.isPending}
                    aria-invalid={Boolean(credentialError)}
                    aria-describedby={credentialError ? "judge-credential-error" : undefined}
                    onChange={(event) => setPassword(event.target.value)}
                    className="h-12 rounded-[0.375rem] ps-11 pe-13 text-base md:text-sm"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={showPassword ? t("hidePassword") : t("showPassword")}
                    aria-controls="judge-password"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute inset-y-0 end-0.5 my-auto size-11 rounded-[0.375rem] text-muted-foreground"
                  >
                    {showPassword ? <EyeSlashIcon aria-hidden /> : <EyeIcon aria-hidden />}
                  </Button>
                </div>
              </div>
              {credentialError && (
                <p id="judge-credential-error" role="alert" className="text-sm text-destructive">
                  {credentialError}
                </p>
              )}
              <Button
                type="submit"
                className="relative h-12 w-full rounded-[0.375rem] px-12 text-sm font-semibold"
                disabled={judgeSignInMutation.isPending}
              >
                {judgeSignInMutation.isPending ? t("submitting") : t("submit")}
                <ArrowRightIcon aria-hidden className="absolute end-4 size-4" />
              </Button>
            </form>
          </section>
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer className="py-8 sm:py-12">
      <div className="mx-auto max-w-lg">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg font-semibold">{t("title")}</CardTitle>
            <CardDescription>{t("description")}</CardDescription>
          </CardHeader>

          {authModeQuery.isPending ? (
            <CardContent className="space-y-3" aria-busy="true">
              <Skeleton className="h-8 w-full" />
              <Skeleton className="h-8 w-full" />
              <Skeleton className="h-9 w-full" />
            </CardContent>
          ) : authModeQuery.isError ? (
            <CardContent>
              <QueryErrorState
                error={authModeQuery.error}
                onRetry={() => void authModeQuery.refetch()}
              />
            </CardContent>
          ) : actorsQuery.isPending ? (
            <CardContent className="space-y-3" aria-busy="true">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </CardContent>
          ) : actorsQuery.isError ? (
            <CardContent>
              <QueryErrorState
                error={actorsQuery.error}
                onRetry={() => void actorsQuery.refetch()}
              />
            </CardContent>
          ) : (
            <form
              onSubmit={(e) => void handleSubmit(e)}
              className="flex flex-col gap-6"
            >
              <CardContent className="space-y-5">
                <div className="space-y-2">
                  <label htmlFor="demo-scenario" className="text-sm font-medium">
                    {t("scenario.label")}
                  </label>
                  <select
                    id="demo-scenario"
                    className="h-10 w-full border border-input bg-background px-3 text-sm"
                    value={scenario}
                    disabled={signInMutation.isPending}
                    onChange={(event) =>
                      setPickedScenario(
                        SCENARIOS.find((option) => option === event.target.value) ?? null,
                      )
                    }
                  >
                    {SCENARIOS.map((option) => (
                      <option key={option} value={option}>
                        {t(`scenario.${option}`)}
                      </option>
                    ))}
                  </select>
                  {scenario !== currentScenario && (
                    <p className="text-xs text-muted-foreground">{t("scenario.freshSandbox")}</p>
                  )}
                </div>
                {customers.length > 0 && (
                  <section className="space-y-2">
                    <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      {t("groups.CUSTOMER")}
                    </h2>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {customers.map((actor) => (
                        <ActorOptionCard
                          key={actor.id}
                          actor={actor}
                          selected={selectedActor?.id === actor.id}
                          disabled={signInMutation.isPending}
                          onSelect={() => setPickedActorId(actor.id)}
                        />
                      ))}
                    </div>
                  </section>
                )}

                {operators.length > 0 && (
                  <section className="space-y-2">
                    <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      {t("groups.OPERATOR")}
                    </h2>
                    <div className="grid grid-cols-1 gap-2">
                      {operators.map((actor) => (
                        <ActorOptionCard
                          key={actor.id}
                          actor={actor}
                          selected={selectedActor?.id === actor.id}
                          disabled={signInMutation.isPending}
                          onSelect={() => setPickedActorId(actor.id)}
                        />
                      ))}
                    </div>
                  </section>
                )}
              </CardContent>

              <CardFooter className="border-t pt-4">
                <Button
                  type="submit"
                  className="w-full"
                  disabled={!selectedActor || signInMutation.isPending}
                >
                  <SignInIcon data-icon="inline-start" aria-hidden />
                  {signInMutation.isPending ? t("submitting") : t("submit")}
                </Button>
              </CardFooter>
            </form>
          )}
        </Card>
      </div>
    </PageContainer>
  );
}
