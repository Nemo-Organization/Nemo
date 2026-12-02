"use client";

import { useEffect } from "react";
import { useTranslations } from "next-intl";

import { PageContainer } from "@/components/layout/page-container";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { roleHomeRoute } from "@/config/routes";
import { useCurrentSession } from "@/hooks/use-session";
import { useRouter } from "@/i18n/navigation";
import { useAuthModeQuery } from "../hooks/use-sign-in";
import { DemoSignInCard } from "./demo-sign-in-card";
import { JudgeSignInView } from "./judge-sign-in-view";

export function SignInView() {
  const t = useTranslations("auth.signIn");
  const router = useRouter();

  const session = useCurrentSession();
  const signedInActor = session.data?.actor ?? null;
  const authModeQuery = useAuthModeQuery();

  useEffect(() => {
    if (signedInActor) {
      router.replace(roleHomeRoute(signedInActor.role));
    }
  }, [router, signedInActor]);

  if (session.isPending || signedInActor || authModeQuery.isPending) {
    return (
      <PageContainer className="py-6 sm:py-12">
        <div className="mx-auto max-w-lg space-y-4" aria-busy="true">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="h-72 w-full" />
        </div>
      </PageContainer>
    );
  }

  if (authModeQuery.isError) {
    return (
      <PageContainer className="py-6 sm:py-12">
        <div className="mx-auto max-w-lg">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg font-semibold">{t("title")}</CardTitle>
            </CardHeader>
            <CardContent>
              <QueryErrorState
                error={authModeQuery.error}
                onRetry={() => void authModeQuery.refetch()}
              />
            </CardContent>
          </Card>
        </div>
      </PageContainer>
    );
  }

  return authModeQuery.data?.mode === "judge" ? <JudgeSignInView /> : <DemoSignInCard />;
}
