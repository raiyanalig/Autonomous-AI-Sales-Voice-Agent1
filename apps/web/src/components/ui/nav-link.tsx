import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils/cn";

export interface NavLinkProps {
  label: string;
  href: string;
  icon: ReactNode;
  active?: boolean;
  /** Reserved navigation for screens that do not exist yet. */
  disabled?: boolean;
  onNavigate?: () => void;
}

export function NavLink({
  label,
  href,
  icon,
  active = false,
  disabled = false,
  onNavigate,
}: NavLinkProps) {
  const content = (
    <>
      <span className="shrink-0">{icon}</span>
      <span className="truncate">{label}</span>
      {disabled ? (
        <span className="ml-auto rounded-full border border-line px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-ink-subtle">
          Soon
        </span>
      ) : null}
    </>
  );

  if (disabled) {
    return (
      <span
        aria-disabled="true"
        title={`${label} is not available in this milestone`}
        className="flex cursor-not-allowed items-center gap-3 rounded-control px-3 py-2 text-sm font-medium text-ink-subtle opacity-70"
      >
        {content}
      </span>
    );
  }

  return (
    <Link
      href={href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center gap-3 rounded-control px-3 py-2 text-sm font-medium transition-colors",
        active
          ? "bg-brand-soft text-brand-ink"
          : "text-ink-muted hover:bg-surface-muted hover:text-ink",
      )}
    >
      {content}
    </Link>
  );
}
