"use client";

import { useTranslations } from "next-intl";
import { CaretLeftIcon, CaretRightIcon } from "@phosphor-icons/react/ssr";

import { Button } from "@/components/ui/button";
import {
  Pagination,
  PaginationContent,
  PaginationEllipsis,
  PaginationItem,
} from "@/components/ui/pagination";
import { cn } from "@/lib/utils";

type PageToken = number | "ellipsis-left" | "ellipsis-right";

function getPageTokens(currentPage: number, totalPages: number): PageToken[] {
  if (totalPages <= 5) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  const tokens: PageToken[] = [1];
  const windowStart = Math.max(2, currentPage - 1);
  const windowEnd = Math.min(totalPages - 1, currentPage + 1);

  if (windowStart > 2) {
    tokens.push(windowStart === 3 ? 2 : "ellipsis-left");
  }
  for (let page = windowStart; page <= windowEnd; page += 1) {
    tokens.push(page);
  }
  if (windowEnd < totalPages - 1) {
    tokens.push(windowEnd === totalPages - 2 ? totalPages - 1 : "ellipsis-right");
  }
  tokens.push(totalPages);

  return tokens;
}

export function CustomPagination({
  page,
  totalPages,
  onPageChange,
  disabled = false,
  className,
}: {
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  disabled?: boolean;
  className?: string;
}) {
  const t = useTranslations("data-table");
  const safeTotalPages = Math.max(1, totalPages);

  if (safeTotalPages <= 1) {
    return null;
  }

  const currentPage = Math.min(Math.max(1, page), safeTotalPages);
  const pageTokens = getPageTokens(currentPage, safeTotalPages);

  return (
    <Pagination
      className={cn("mx-0 flex-wrap items-center justify-between gap-2", className)}
    >
      <p className="text-xs text-muted-foreground tabular-nums">
        {t("page", { page: currentPage, total: safeTotalPages })}
      </p>
      <PaginationContent className="gap-1.5">
        <PaginationItem>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled || currentPage <= 1}
            onClick={() => onPageChange(currentPage - 1)}
            className="h-9 px-3 sm:h-7 sm:px-2.5"
          >
            <CaretLeftIcon data-icon="inline-start" aria-hidden />
            {t("previous")}
          </Button>
        </PaginationItem>

        {pageTokens.map((token) => (
          <PaginationItem key={token} className="hidden sm:block">
            {typeof token === "number" ? (
              <Button
                type="button"
                variant={token === currentPage ? "default" : "outline"}
                size="sm"
                aria-current={token === currentPage ? "page" : undefined}
                disabled={disabled}
                onClick={() => onPageChange(token)}
                className="h-7 min-w-7 px-2 tabular-nums"
              >
                {token}
              </Button>
            ) : (
              <PaginationEllipsis className="size-7 text-muted-foreground" />
            )}
          </PaginationItem>
        ))}

        <PaginationItem>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled || currentPage >= safeTotalPages}
            onClick={() => onPageChange(currentPage + 1)}
            className="h-9 px-3 sm:h-7 sm:px-2.5"
          >
            {t("next")}
            <CaretRightIcon data-icon="inline-end" aria-hidden />
          </Button>
        </PaginationItem>
      </PaginationContent>
    </Pagination>
  );
}
