import type * as React from "react";

import { Badge } from "@/components/ui/badge";
import { TONE_BADGE, type SemanticTone } from "@/lib/ui/status-tones";
import { cn } from "@/lib/utils";

// Outline badge styled by semantic tone (primary, info, warn, danger, muted).
export function StatusBadge({
  tone,
  className,
  children,
}: {
  tone: SemanticTone;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <Badge variant="outline" className={cn(TONE_BADGE[tone], className)}>
      {children}
    </Badge>
  );
}
