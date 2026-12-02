"use client";

import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { shortId } from "@/lib/format";
import type { NoticePreviewDto } from "../../types";

export function NoticeAudienceList({ preview }: { preview: NoticePreviewDto }) {
  const t = useTranslations("operator.notice");
  const batchLabel = preview.batch_label ?? shortId(preview.batch_id);

  const ordersByActor = new Map<string, string[]>();
  for (const item of preview.recipient_orders ?? []) {
    const existing = ordersByActor.get(item.actor_id) ?? [];
    existing.push(item.order_reference);
    ordersByActor.set(item.actor_id, existing);
  }

  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">
        {t("audience", { count: preview.count, batch: batchLabel })}
      </p>
      <ul className="max-h-64 divide-y overflow-y-auto border">
        {preview.recipients.map((actor) => {
          const actorOrders = ordersByActor.get(actor.id) ?? [];
          return (
            <li
              key={actor.id}
              className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 text-sm"
            >
              <span className="min-w-0 [overflow-wrap:anywhere]">
                {actor.display_name}
                <span className="ml-2 font-mono text-xs text-muted-foreground">
                  {shortId(actor.id)}
                </span>
              </span>
              {actorOrders.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {actorOrders.map((ref) => (
                    <Badge key={ref} variant="secondary" className="font-mono text-xs">
                      {ref}
                    </Badge>
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      <p className="text-xs text-muted-foreground">
        {t("derivedFrom", { batch: batchLabel })}
      </p>
    </div>
  );
}
