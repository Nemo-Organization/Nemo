import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { SignInView } from "@/features/auth";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("auth");
  return { title: t("name") };
}

export default function SignInPage() {
  return <SignInView />;
}
