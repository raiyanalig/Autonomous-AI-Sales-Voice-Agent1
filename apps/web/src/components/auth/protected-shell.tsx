"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { LoadingScreen } from "@/components/auth/loading-screen";
import { useAuth } from "@/components/auth/auth-provider";
import { AppShell } from "@/components/layout/app-shell";

/**
 * Protects the dashboard: unauthenticated users go to /login, and users
 * without an active organization must choose one first.
 */
export function ProtectedShell({ children }: { children: ReactNode }) {
  const { status, activeOrganization } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace("/login");
    } else if (status === "authenticated" && !activeOrganization) {
      router.replace("/select-organization");
    }
  }, [status, activeOrganization, router]);

  if (status !== "authenticated" || !activeOrganization) {
    return <LoadingScreen />;
  }

  return <AppShell>{children}</AppShell>;
}
