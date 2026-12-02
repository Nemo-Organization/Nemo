"use client";

import { useState } from "react";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useMarkNotificationReadMutation } from "../../hooks/use-transfer-mutations";
import { useNotificationsQuery } from "../../hooks/use-transfer-queries";
import { NoticeListCard } from "./notice-list-card";

const ALERTS_PAGE_SIZE = 5;

export function AlertsTab() {
  const notifyError = useApiErrorToast();
  const [page, setPage] = useState(1);
  const notificationsQuery = useNotificationsQuery({
    limit: ALERTS_PAGE_SIZE,
    offset: (page - 1) * ALERTS_PAGE_SIZE,
  });
  const markReadMutation = useMarkNotificationReadMutation();

  if (notificationsQuery.isPending) {
    return <PanelSkeleton columns={1} />;
  }
  if (notificationsQuery.isError) {
    return (
      <QueryErrorState
        error={notificationsQuery.error}
        onRetry={() => void notificationsQuery.refetch()}
      />
    );
  }

  const totalPages = Math.max(
    1,
    Math.ceil(notificationsQuery.data.total / ALERTS_PAGE_SIZE),
  );
  const currentPage = Math.min(page, totalPages);

  const handleMarkRead = async (noticeId: string) => {
    try {
      await markReadMutation.mutateAsync(noticeId);
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <NoticeListCard
      notices={notificationsQuery.data.items}
      page={currentPage}
      totalPages={totalPages}
      isFetching={notificationsQuery.isFetching}
      onPageChange={(nextPage) => setPage(Math.min(Math.max(1, nextPage), totalPages))}
      onMarkRead={(id) => void handleMarkRead(id)}
    />
  );
}
