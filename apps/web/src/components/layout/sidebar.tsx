"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { navigation, type IconKey, type NavigationItem } from "@/config/navigation";
import {
  AnalyticsIcon,
  CallsIcon,
  CloseIcon,
  CompanyIcon,
  ContactIcon,
  KnowledgeIcon,
  LeadsIcon,
  OverviewIcon,
  PipelineIcon,
  SettingsIcon,
  SparkIcon,
  VoiceIcon,
} from "@/components/ui/icons";
import { NavLink } from "@/components/ui/nav-link";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { can, type Permission } from "@/lib/auth/permissions";
import { cn } from "@/lib/utils/cn";

const ICONS: Record<IconKey, (props: { className?: string }) => ReactNode> = {
  overview: OverviewIcon,
  leads: LeadsIcon,
  pipeline: PipelineIcon,
  companies: CompanyIcon,
  contacts: ContactIcon,
  calls: CallsIcon,
  voice: VoiceIcon,
  knowledge: KnowledgeIcon,
  analytics: AnalyticsIcon,
  settings: SettingsIcon,
};

const ROLE_LABELS = {
  owner: "Owner",
  admin: "Admin",
  manager: "Manager",
  representative: "Representative",
} as const;

const REQUIRED_PERMISSION: Partial<Record<NavigationItem["label"], Permission>> = {
  "Voice test": "calls:takeover",
  "Knowledge Base": "knowledge:read",
  Analytics: "analytics:read",
  Settings: "settings:manage",
};

export interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const pathname = usePathname();
  const { activeOrganization } = useAuth();
  const role = activeOrganization?.role ?? null;

  const items = navigation.filter((item) => {
    const required = REQUIRED_PERMISSION[item.label];
    return required ? can(role, required) : true;
  });

  return (
    <>
      <div
        aria-hidden="true"
        onClick={onClose}
        className={cn(
          "fixed inset-0 z-40 bg-ink/40 backdrop-blur-sm transition-opacity lg:hidden",
          open ? "opacity-100" : "pointer-events-none opacity-0",
        )}
      />

      <aside
        aria-label="Primary navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-line bg-surface transition-transform duration-200 ease-out lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-16 items-center gap-3 border-b border-line px-5">
          <span
            aria-hidden="true"
            className="flex size-9 items-center justify-center rounded-control bg-brand text-white"
          >
            <SparkIcon className="size-5" />
          </span>
          <span className="min-w-0">
            <span className="block truncate text-sm font-semibold tracking-tight text-ink">
              SalesPilot AI
            </span>
            <span className="block truncate text-xs text-ink-subtle">
              {activeOrganization?.organization_name ?? "AI sales platform"}
            </span>
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation"
            className="ml-auto rounded-control p-1.5 text-ink-muted hover:bg-surface-muted lg:hidden"
          >
            <CloseIcon className="size-5" />
          </button>
        </div>

        <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {items.map((item) => {
            const Icon = ICONS[item.icon];
            return (
              <NavLink
                key={item.label}
                label={item.label}
                href={item.href}
                icon={<Icon className="size-4" />}
                active={item.implemented && pathname === item.href}
                disabled={!item.implemented}
                onNavigate={onClose}
              />
            );
          })}
        </nav>

        <div className="border-t border-line px-5 py-4">
          {role ? (
            <p className="text-xs font-medium text-ink-muted">
              {ROLE_LABELS[role]}
            </p>
          ) : null}
          <div className="mt-1">
            <StatusIndicator tone="success">Voice test available</StatusIndicator>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-ink-subtle">
            CRM and local voice testing are live. Knowledge and analytics arrive
            in later phases.
          </p>
        </div>
      </aside>
    </>
  );
}
