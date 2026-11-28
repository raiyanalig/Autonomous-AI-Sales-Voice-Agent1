"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { LoadingScreen } from "@/components/auth/loading-screen";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorDisplay } from "@/components/ui/error-display";
import { ArrowRightIcon } from "@/components/ui/icons";
import { authErrorMessage } from "@/lib/auth/messages";

const ROLE_LABELS = {
  owner: "Owner",
  admin: "Admin",
  manager: "Manager",
  representative: "Representative",
} as const;

export function OrganizationSelection() {
  const {
    status,
    organizations,
    activeOrganization,
    selectOrganization,
    logout,
  } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pendingId, setPendingId] = useState<string | null>(null);

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace("/login");
    }
  }, [status, router]);

  if (status !== "authenticated") {
    return <LoadingScreen label="Loading your organizations…" />;
  }

  async function choose(organizationId: string) {
    setError(null);
    setPendingId(organizationId);
    try {
      await selectOrganization(organizationId);
      router.replace("/");
    } catch (caught) {
      setError(authErrorMessage(caught));
      setPendingId(null);
    }
  }

  async function signOut() {
    await logout();
    router.replace("/login");
  }

  return (
    <div>
      <h1 className="text-xl font-semibold tracking-tight text-ink">
        Choose an organization
      </h1>
      <p className="mt-1 text-sm text-ink-muted">
        Your account belongs to more than one workspace. Select the one you want
        to work in; every request is scoped to it.
      </p>

      {error ? <ErrorDisplay message={error} className="mt-4" /> : null}

      <ul className="mt-6 space-y-3">
        {organizations.map((organization) => {
          const suspended =
            organization.status === "suspended" ||
            organization.organization_status === "suspended";
          const isActive =
            activeOrganization?.organization_id === organization.organization_id;
          return (
            <li key={organization.organization_id}>
              <div className="flex items-center justify-between gap-3 rounded-control border border-line px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-ink">
                    {organization.organization_name}
                  </p>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <Badge tone="brand">{ROLE_LABELS[organization.role]}</Badge>
                    {suspended ? <Badge tone="warning">Suspended</Badge> : null}
                    {isActive ? <Badge tone="success">Current</Badge> : null}
                  </div>
                </div>
                <Button
                  size="sm"
                  variant={isActive ? "secondary" : "primary"}
                  disabled={suspended || pendingId !== null}
                  onClick={() => void choose(organization.organization_id)}
                >
                  {pendingId === organization.organization_id ? "Opening…" : "Open"}
                  {!isActive ? <ArrowRightIcon className="size-3.5" /> : null}
                </Button>
              </div>
            </li>
          );
        })}
      </ul>

      {organizations.length === 0 ? (
        <p className="mt-6 text-sm text-ink-muted">
          You are not an active member of any organization.
        </p>
      ) : null}

      <div className="mt-6 border-t border-line pt-4">
        <Button variant="ghost" size="sm" onClick={() => void signOut()}>
          Sign out
        </Button>
      </div>
    </div>
  );
}
