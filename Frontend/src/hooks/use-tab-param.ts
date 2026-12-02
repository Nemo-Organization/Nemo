"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

const CHANGE_EVENT = "tabparamchange";

function subscribe(onChange: () => void) {
  window.addEventListener("popstate", onChange);
  window.addEventListener(CHANGE_EVENT, onChange);
  return () => {
    window.removeEventListener("popstate", onChange);
    window.removeEventListener(CHANGE_EVENT, onChange);
  };
}

const readParam = (param: string) => new URLSearchParams(window.location.search).get(param);

// Use replaceState to avoid polluting browser history.
export function setPageParam(param: string, value: string) {
  const url = new URL(window.location.href);
  url.searchParams.set(param, value);
  window.history.replaceState(null, "", url);
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

export type TabDirection = -1 | 0 | 1;

export function usePageParam(param: string, serverValue?: string) {
  const value = useSyncExternalStore(
    subscribe,
    () => readParam(param),
    () => serverValue ?? null,
  );
  return [value, (next: string) => setPageParam(param, next)] as const;
}

// Syncs active tab with ?tab= via window.location (keeps static pages prerenderable).
export function useTabParam<T extends string>(
  tabs: readonly T[],
  {
    fallback,
    serverValue,
    param = "tab",
  }: { fallback: T; serverValue?: string; param?: string },
) {
  const [raw] = usePageParam(param, serverValue);
  const active = tabs.find((tab) => tab === raw) ?? fallback;
  const [prevActive, setPrevActive] = useState<T>(active);
  const [direction, setDirection] = useState<TabDirection>(0);

  if (active !== prevActive) {
    setPrevActive(active);
    setDirection(tabs.indexOf(active) > tabs.indexOf(prevActive) ? 1 : -1);
  }

  // Normalize missing/invalid param to fallback on mount.
  useEffect(() => {
    const current = readParam(param);
    if (!tabs.some((tab) => tab === current)) setPageParam(param, fallback);
  }, [tabs, fallback, param]);

  const setActive = (next: T) => {
    if (next === active) return;
    setPageParam(param, next);
  };

  return { active, setActive, direction };
}
