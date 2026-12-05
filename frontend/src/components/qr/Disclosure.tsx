import type { ReactNode } from "react";
import { ChevronDown } from "lucide-react";

/** A native <details> section: keyboard and screen-reader support for free. */
export function Disclosure({
  title,
  summary,
  defaultOpen = false,
  children,
}: {
  title: string;
  summary?: string;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  return (
    <details open={defaultOpen} className="group border-b last:border-b-0">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-6 py-4 text-sm [&::-webkit-details-marker]:hidden">
        <span className="font-semibold">{title}</span>
        <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
          {summary && (
            <span className="truncate group-open:hidden">{summary}</span>
          )}
          <ChevronDown
            className="h-4 w-4 shrink-0 transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </span>
      </summary>
      <div className="space-y-4 px-6 pb-5">{children}</div>
    </details>
  );
}
