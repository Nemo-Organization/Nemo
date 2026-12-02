"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { SignInIcon } from "@phosphor-icons/react/ssr";

import { PageContainer } from "@/components/layout/page-container";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { FormField } from "@/components/shared/forms/form-field";
import { NativeSelect } from "@/components/shared/forms/native-select";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { roleHomeRoute } from "@/config/routes";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useRouter } from "@/i18n/navigation";
import { readDemoMeta } from "@/lib/api/session";
import type { ActorDto, DemoScenarioDto } from "@/lib/api/types";
import { useSignInActorsQuery, useSignInMutation } from "../hooks/use-sign-in";
import { ActorOptionCard } from "./actor-option-card";

const SCENARIOS = ["MAIN_REFUND", "FALSE_POSITIVE", "INSUFFICIENT_EVIDENCE"] as const;

export function DemoSignInCard() {
  const t = useTranslations("auth.signIn");
  const router = useRouter();
  const notifyError = useApiErrorToast();

  const actorsQuery = useSignInActorsQuery(true);
  const signInMutation = useSignInMutation();

  const [pickedActorId, setPickedActorId] = useState<string | null>(null);
  const [pickedScenario, setPickedScenario] = useState<DemoScenarioDto | null>(null);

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

  return (
    <PageContainer className="py-6 sm:py-12">
      <div className="mx-auto max-w-lg">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg font-semibold">
              <h1>{t("title")}</h1>
            </CardTitle>
            <CardDescription>{t("description")}</CardDescription>
          </CardHeader>

          {actorsQuery.isPending ? (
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
              onSubmit={(event) => void handleSubmit(event)}
              className="flex flex-col gap-6"
            >
              <CardContent className="space-y-5">
                <FormField
                  htmlFor="demo-scenario"
                  label={t("scenario.label")}
                  hint={scenario !== currentScenario ? t("scenario.freshSandbox") : undefined}
                >
                  <NativeSelect
                    id="demo-scenario"
                    className="h-10"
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
                  </NativeSelect>
                </FormField>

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
                  variant="brand"
                  size="lg"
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
