"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";

// Use replaceState to avoid polluting browser history; Next.js mirrors replaceState into useSearchParams.
export function setPageParams(updates: Record<string, string>) {
  const url = new URL(window.location.href);
  for (const [param, value] of Object.entries(updates)) {
    url.searchParams.set(param, value);
  }
  window.history.replaceState(null, "", url.toString());
}

export function setPageParam(param: string, value: string) {
  setPageParams({ [param]: value });
}

export type TabDirection = -1 | 0 | 1;

export function usePageParam(param: string) {
  const searchParams = useSearchParams();
  const value = searchParams.get(param);
  return [value, (next: string) => setPageParam(param, next)] as const;
}

// Syncs active tab with URL search params via Next.js App Router (atomic with route transitions).
export function useTabParam<T extends string>(
  tabs: readonly T[],
  {
    fallback,
    param = "tab",
  }: { fallback: T; param?: string },
) {
  const [raw] = usePageParam(param);
  const active = tabs.find((tab) => tab === raw) ?? fallback;
  const [prevActive, setPrevActive] = useState<T>(active);
  const [direction, setDirection] = useState<TabDirection>(0);

  if (active !== prevActive) {
    setPrevActive(active);
    setDirection(tabs.indexOf(active) > tabs.indexOf(prevActive) ? 1 : -1);
  }

  // Normalize missing/invalid param to fallback whenever the route is active.
  useEffect(() => {
    if (!tabs.some((tab) => tab === raw)) {
      setPageParam(param, fallback);
    }
  }, [raw, tabs, fallback, param]);

  const setActive = (next: T) => {
    if (next === active) return;
    setPageParam(param, next);
  };

  return { active, setActive, direction };
}
