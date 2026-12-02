import Image from "next/image";
import { ImageIcon } from "@phosphor-icons/react/ssr";

import { buildApiUrl } from "@/lib/api/client";

// Authenticated preview + original link for an uploaded analysis screenshot.
export function EvidenceImage({
  analysisId,
  alt,
  openLabel,
  title,
}: {
  analysisId: string;
  alt: string;
  openLabel: string;
  title?: string;
}) {
  const url = buildApiUrl(`/analyses/${analysisId}/evidence`);

  return (
    <div className="space-y-2 border border-dashed border-input bg-secondary/25 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {title && <p className="text-xs font-medium text-muted-foreground">{title}</p>}
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-primary underline underline-offset-2"
        >
          <ImageIcon className="size-4" aria-hidden />
          {openLabel}
        </a>
      </div>
      <Image
        src={url}
        alt={alt}
        width={640}
        height={360}
        unoptimized
        className="max-h-60 max-w-full w-auto border object-contain"
      />
    </div>
  );
}
