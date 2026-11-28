import type { ReactNode } from "react";

import { cn } from "@/lib/utils/cn";

export type StatusTone = "neutral" | "success" | "warning" | "danger" | "info";

const DOT: Record<StatusTone, string> = {
  neutral: "bg-ink-subtle",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
};

const TEXT: Record<StatusTone, string> = {
  neutral: "text-ink-muted",
  success: "text-success",
  warning: "text-warning",
  danger: "text-danger",
  info: "text-info",
};

export interface StatusIndicatorProps {
  tone: StatusTone;
  children: ReactNode;
  className?: string;
}

export function StatusIndicator({
  tone,
  children,
  className,
}: StatusIndicatorProps) {
  return (
    <span
      className={cn("inline-flex items-center gap-2 text-xs font-medium", className)}
    >
      <span
        aria-hidden="true"
        className={cn("size-2 rounded-full", DOT[tone])}
      />
      <span className={TEXT[tone]}>{children}</span>
    </span>
  );
}
