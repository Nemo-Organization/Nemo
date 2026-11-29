import { Skeleton } from "@/components/ui/skeleton";

// Standard 1- or 2-column loading placeholder for tab panels and queues.
export function PanelSkeleton({ columns = 2 }: { columns?: 1 | 2 }) {
  return (
    <div
      className={columns === 2 ? "grid grid-cols-1 gap-6 lg:grid-cols-2" : "space-y-3"}
      aria-busy="true"
    >
      <Skeleton className="h-72 w-full" />
      {columns === 2 && <Skeleton className="h-72 w-full" />}
    </div>
  );
}
