import type { Metadata } from "next";
import type { ReactNode } from "react";

import { SparkIcon } from "@/components/ui/icons";

export const metadata: Metadata = {
  title: "Sign in · SalesPilot AI",
};

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh bg-canvas">
      <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col justify-center px-4 py-12">
        <div className="mb-6 flex items-center gap-3">
          <span
            aria-hidden="true"
            className="flex size-10 items-center justify-center rounded-control bg-brand text-white"
          >
            <SparkIcon className="size-5" />
          </span>
          <span>
            <span className="block text-sm font-semibold tracking-tight text-ink">
              SalesPilot AI
            </span>
            <span className="block text-xs text-ink-subtle">
              AI sales platform
            </span>
          </span>
        </div>

        <div className="rounded-card border border-line bg-surface p-6 shadow-card sm:p-8">
          {children}
        </div>

        <p className="mt-6 text-center text-xs text-ink-subtle">
          Sessions are protected with short-lived tokens and rotating refresh
          cookies.
        </p>
      </div>
    </div>
  );
}
