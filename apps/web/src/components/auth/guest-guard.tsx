"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { LoadingScreen } from "@/components/auth/loading-screen";
import { useAuth } from "@/components/auth/auth-provider";

/** Keeps signed-in users away from login/register/selection dead ends. */
export function GuestGuard({ children }: { children: ReactNode }) {
  const { status, activeOrganization } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "authenticated") {
      router.replace(activeOrganization ? "/" : "/select-organization");
    }
  }, [status, activeOrganization, router]);

  if (status !== "unauthenticated") {
    return <LoadingScreen label="Checking your session…" />;
  }

  return <>{children}</>;
}
