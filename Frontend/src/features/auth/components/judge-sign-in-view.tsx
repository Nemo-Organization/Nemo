"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import { useTranslations } from "next-intl";
import {
  EyeIcon,
  EyeSlashIcon,
  LockSimpleIcon,
  ShieldCheckIcon,
  SignInIcon,
  UserIcon,
} from "@phosphor-icons/react/ssr";

import { PageContainer } from "@/components/layout/page-container";
import { FormField } from "@/components/shared/forms/form-field";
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
import { roleHomeRoute } from "@/config/routes";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useRouter } from "@/i18n/navigation";
import { extractApiError } from "@/lib/api/client";
import { useJudgeSignInMutation } from "../hooks/use-sign-in";

export function JudgeSignInView() {
  const t = useTranslations("auth.signIn");
  const app = useTranslations("common.app");
  const router = useRouter();
  const notifyError = useApiErrorToast();
  const judgeSignInMutation = useJudgeSignInMutation();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [credentialError, setCredentialError] = useState<string | null>(null);
  const usernameInput = useRef<HTMLInputElement>(null);

  const handleSubmit = async (event: React.FormEvent) => {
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

  return (
    <PageContainer className="py-4 sm:py-10 lg:py-16">
      <div className="mx-auto grid max-w-5xl grid-cols-1 items-stretch gap-6 md:grid-cols-[minmax(0,1.1fr)_minmax(0,25rem)] md:items-center md:gap-8 lg:gap-12">
        <section className="relative overflow-hidden border border-t-4 border-t-brand-yellow bg-card px-5 py-6 shadow-2xs sm:px-8 sm:py-10 lg:px-10 lg:py-12">
          <div
            aria-hidden
            className="pointer-events-none absolute -top-24 -right-24 size-72 rounded-full bg-brand-sky/25 blur-3xl dark:bg-brand-sky/18"
          />
          <div
            aria-hidden
            className="pointer-events-none absolute -bottom-24 -left-16 size-64 rounded-full bg-brand-yellow/30 blur-3xl dark:bg-brand-yellow/15"
          />

          <div className="relative space-y-4 md:space-y-5">
            <p className="inline-flex items-center gap-2 border border-brand-sky/50 bg-secondary px-3 py-1 text-xs font-medium text-primary">
              <ShieldCheckIcon className="size-3.5 shrink-0 text-brand-sky" weight="duotone" aria-hidden />
              {t("eyebrow")}
            </p>

            <div className="flex items-center gap-3.5 md:block md:space-y-4">
              <Image
                src="/icon.png"
                alt=""
                width={44}
                height={44}
                loading="eager"
                className="size-9 shrink-0 object-contain dark:invert md:size-11"
              />
              <div className="min-w-0 space-y-1.5 md:space-y-2.5">
                <p className="text-2xl font-semibold leading-tight tracking-tight text-foreground sm:text-3xl">
                  {app("name")}
                </p>
                <p className="max-w-[34ch] text-xs leading-relaxed text-muted-foreground sm:text-sm md:text-base">
                  {app("description")}
                </p>
              </div>
            </div>
          </div>
        </section>

        <Card className="w-full">
          <CardHeader>
            <CardTitle className="text-lg font-semibold">
              <h1 id="judge-sign-in-title">{t("submit")}</h1>
            </CardTitle>
            <CardDescription>{t("judgeDescription")}</CardDescription>
          </CardHeader>

          <form
            onSubmit={(event) => void handleSubmit(event)}
            className="flex flex-col gap-6"
          >
            <CardContent className="space-y-4">
              <FormField htmlFor="judge-username" label={t("username")}>
                <div className="relative">
                  <UserIcon
                    aria-hidden
                    className="pointer-events-none absolute inset-y-0 start-3 my-auto size-4 text-muted-foreground"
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
                    className="h-10 ps-9 pe-3 text-sm md:text-sm"
                  />
                </div>
              </FormField>

              <FormField htmlFor="judge-password" label={t("password")}>
                <div className="relative">
                  <LockSimpleIcon
                    aria-hidden
                    className="pointer-events-none absolute inset-y-0 start-3 my-auto size-4 text-muted-foreground"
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
                    className="h-10 ps-9 pe-11 text-sm md:text-sm"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={showPassword ? t("hidePassword") : t("showPassword")}
                    aria-controls="judge-password"
                    onClick={() => setShowPassword((visible) => !visible)}
                    className="absolute inset-y-0 end-0.5 my-auto size-9 text-muted-foreground hover:text-foreground"
                  >
                    {showPassword ? <EyeSlashIcon aria-hidden /> : <EyeIcon aria-hidden />}
                  </Button>
                </div>
              </FormField>

              {credentialError && (
                <p
                  id="judge-credential-error"
                  role="alert"
                  className="border border-destructive/30 bg-destructive/5 px-3 py-2.5 text-xs text-destructive"
                >
                  {credentialError}
                </p>
              )}
            </CardContent>

            <CardFooter className="border-t pt-4">
              <Button
                type="submit"
                variant="brand"
                size="lg"
                className="w-full"
                disabled={judgeSignInMutation.isPending}
              >
                <SignInIcon data-icon="inline-start" aria-hidden />
                {judgeSignInMutation.isPending ? t("submitting") : t("submit")}
              </Button>
            </CardFooter>
          </form>
        </Card>
      </div>
    </PageContainer>
  );
}
