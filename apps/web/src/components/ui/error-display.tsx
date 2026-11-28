import type { ReactNode } from "react";

import { cn } from "@/lib/utils/cn";
import { AlertIcon } from "@/components/ui/icons";

export interface ErrorDisplayProps {
  message: string;
  requestId?: string | null;
  action?: ReactNode;
  className?: string;
}

export function ErrorDisplay({
  message,
  requestId,
  action,
  className,
}: ErrorDisplayProps) {
  return (
    <div
      role="alert"
      className={cn(
        "rounded-control border border-danger-soft bg-danger-soft px-4 py-3",
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <AlertIcon className="mt-0.5 size-4 shrink-0 text-danger" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-danger">{message}</p>
          {requestId ? (
            <p className="mt-1 text-xs text-danger/80">
              Request ID: <span className="font-mono">{requestId}</span>
            </p>
          ) : null}
          {action ? <div className="mt-3">{action}</div> : null}
        </div>
      </div>
    </div>
  );
}
