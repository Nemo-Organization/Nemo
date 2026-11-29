import { Suspense } from "react";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { DetailSkeleton, ReportDetailView } from "@/features/operator";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("operator");
  return { title: t("name") };
}

async function ReportDetailContent({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  const { id } = await params;
  const { tab } = await searchParams;

  return (
    <ReportDetailView
      reportId={id}
      initialTab={typeof tab === "string" ? tab : undefined}
    />
  );
}

export default function ReportDetailPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  return (
    <Suspense fallback={<DetailSkeleton />}>
      <ReportDetailContent params={params} searchParams={searchParams} />
    </Suspense>
  );
}
