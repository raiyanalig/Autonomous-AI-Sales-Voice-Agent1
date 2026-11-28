"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { Badge } from "@/components/ui/badge";
import { MenuIcon } from "@/components/ui/icons";
import { pageTitles } from "@/config/navigation";

const ROLE_LABELS = {
  owner: "Owner",
  admin: "Admin",
  manager: "Manager",
  representative: "Representative",
} as const;

function initials(name: string | undefined): string {
  if (!name) {
    return "SP";
  }
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = parts.slice(0, 2).map((part) => part[0]?.toUpperCase() ?? "");
  return letters.join("") || "SP";
}

export interface TopbarProps {
  onMenu: () => void;
}

export function Topbar({ onMenu }: TopbarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    activeOrganization,
    organizations,
    logout,
    logoutEverywhere,
  } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const title =
    pageTitles[pathname] ??
    (pathname.startsWith("/leads/") ? "Lead detail" : "SalesPilot AI");

  async function signOut(everywhere: boolean) {
    setMenuOpen(false);
    if (everywhere) {
      await logoutEverywhere();
    } else {
      await logout();
    }
    router.replace("/login");
  }

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface/85 backdrop-blur">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onMenu}
          aria-label="Open navigation"
          className="rounded-control p-2 text-ink-muted hover:bg-surface-muted lg:hidden"
        >
          <MenuIcon className="size-5" />
        </button>

        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-ink">{title}</p>
          <p className="hidden truncate text-xs text-ink-subtle sm:block">
            {activeOrganization?.organization_name ?? "SalesPilot AI workspace"}
          </p>
        </div>

        <div className="ml-auto flex items-center gap-3">
          {activeOrganization ? (
            <div className="hidden items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 md:flex">
              <span className="max-w-48 truncate text-xs font-medium text-ink">
                {activeOrganization.organization_name}
              </span>
              <Badge tone="brand">{ROLE_LABELS[activeOrganization.role]}</Badge>
            </div>
          ) : null}

          <div className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((value) => !value)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              aria-label="Account menu"
              className="flex size-9 items-center justify-center rounded-full border border-line bg-surface-muted text-xs font-semibold text-ink-muted hover:bg-surface"
            >
              {initials(user?.full_name)}
            </button>

            {menuOpen ? (
              <>
                <button
                  type="button"
                  aria-hidden="true"
                  tabIndex={-1}
                  onClick={() => setMenuOpen(false)}
                  className="fixed inset-0 z-40 cursor-default"
                />
                <div
                  role="menu"
                  aria-label="Account"
                  className="absolute right-0 z-50 mt-2 w-64 rounded-card border border-line bg-surface p-2 shadow-card"
                >
                  <div className="px-2 py-2">
                    <p className="truncate text-sm font-medium text-ink">
                      {user?.full_name}
                    </p>
                    <p className="truncate text-xs text-ink-subtle">{user?.email}</p>
                    {activeOrganization ? (
                      <p className="mt-1 text-xs text-ink-muted">
                        {ROLE_LABELS[activeOrganization.role]} ·{" "}
                        {activeOrganization.organization_name}
                      </p>
                    ) : null}
                  </div>

                  <div className="my-1 border-t border-line" />

                  {organizations.length > 1 ? (
                    <Link
                      href="/select-organization"
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="block rounded-control px-2 py-2 text-sm text-ink-muted hover:bg-surface-muted hover:text-ink"
                    >
                      Switch organization
                    </Link>
                  ) : null}

                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => void signOut(false)}
                    className="block w-full rounded-control px-2 py-2 text-left text-sm text-ink-muted hover:bg-surface-muted hover:text-ink"
                  >
                    Sign out
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => void signOut(true)}
                    className="block w-full rounded-control px-2 py-2 text-left text-sm text-ink-muted hover:bg-surface-muted hover:text-ink"
                  >
                    Sign out everywhere
                  </button>
                </div>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </header>
  );
}
