"use client";

import { createElement, useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";

import { RingingBellIcon } from "@/components/shared/feedback/ringing-bell-icon";
import type { PaginationParams } from "@/lib/api/client";
import { transferQueryKeys, useNotificationsQuery } from "./use-transfer-queries";

const NOTICE_POLL_INTERVAL_MS = 5_000;
const WATCHER_LIMIT = 50;

// Polls customer notifications every 5s and raises a toast when new operator notices arrive.
export function useNotificationWatcher({
  onOpenAlerts,
}: {
  onOpenAlerts: () => void;
}) {
  const t = useTranslations("transfer.alerts");
  const queryClient = useQueryClient();
  const seenIdsRef = useRef<Set<string> | null>(null);

  const notificationsQuery = useNotificationsQuery(
    { limit: WATCHER_LIMIT },
    true,
    {
      refetchInterval: NOTICE_POLL_INTERVAL_MS,
    },
  );

  const items = notificationsQuery.data?.items;

  useEffect(() => {
    if (!items) return;

    const seenIds = seenIdsRef.current;
    if (!seenIds) {
      seenIdsRef.current = new Set(items.map((item) => item.id));
      return;
    }

    const newNotices = items.filter(
      (item) => !seenIds.has(item.id) && item.read_at === null,
    );
    for (const item of items) {
      seenIds.add(item.id);
    }

    if (newNotices.length === 0) return;

    void queryClient.invalidateQueries({
      queryKey: transferQueryKeys.notifications(),
      predicate: (query) => {
        const params = query.queryKey[2] as PaginationParams | undefined;
        return !(params?.limit === WATCHER_LIMIT && params?.offset === undefined);
      },
    });

    const message =
      newNotices.length === 1
        ? t("newNoticeToast", { title: newNotices[0].title })
        : t("newNoticesToast", { count: newNotices.length });

    toast.info(message, {
      icon: createElement(RingingBellIcon),
      action: {
        label: t("newNoticeAction"),
        onClick: onOpenAlerts,
      },
    });
  }, [items, onOpenAlerts, queryClient, t]);
}
