"use client";

import { PanelSkeleton } from "@/components/shared/feedback/panel-skeleton";
import { QueryErrorState } from "@/components/shared/feedback/query-error-state";
import { useOrdersQuery } from "../../hooks/use-transfer-queries";
import { RefundListCard } from "./refund-list-card";

export function RefundsTab() {
  const ordersQuery = useOrdersQuery({ limit: 100 });

  if (ordersQuery.isPending) {
    return <PanelSkeleton columns={1} />;
  }
  if (ordersQuery.isError) {
    return (
      <QueryErrorState
        error={ordersQuery.error}
        onRetry={() => void ordersQuery.refetch()}
      />
    );
  }

  return <RefundListCard orders={ordersQuery.data.items} />;
}
