"use client";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useApiErrorToast } from "@/hooks/use-api-error-toast";
import { useMarkNotificationReadMutation } from "../../hooks/use-transfer-mutations";
import {
  useNotificationsQuery,
  useOrdersQuery,
} from "../../hooks/use-transfer-queries";
import { NoticeListCard } from "./notice-list-card";
import { RefundListCard } from "./refund-list-card";

export function RefundsTab() {
  const notifyError = useApiErrorToast();
  const ordersQuery = useOrdersQuery({ limit: 50 });
  const notificationsQuery = useNotificationsQuery({ limit: 50 });
  const markReadMutation = useMarkNotificationReadMutation();

  if (ordersQuery.isPending || notificationsQuery.isPending) {
    return <PanelSkeleton />;
  }
  if (ordersQuery.isError) {
    return (
      <QueryErrorState
        error={ordersQuery.error}
        onRetry={() => void ordersQuery.refetch()}
      />
    );
  }
  if (notificationsQuery.isError) {
    return (
      <QueryErrorState
        error={notificationsQuery.error}
        onRetry={() => void notificationsQuery.refetch()}
      />
    );
  }

  const handleMarkRead = async (noticeId: string) => {
    try {
      await markReadMutation.mutateAsync(noticeId);
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <RefundListCard orders={ordersQuery.data.items} />
      <NoticeListCard
        notices={notificationsQuery.data.items}
        onMarkRead={(id) => void handleMarkRead(id)}
      />
    </div>
  );
}
