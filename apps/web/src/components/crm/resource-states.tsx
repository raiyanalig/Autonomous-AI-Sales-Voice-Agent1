"use client";

import type { ReactNode } from "react";

import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function CrmLoading({ label = "Loading…" }: { label?: string }) {
  return (
    <Card>
      <CardContent className="space-y-3 py-6" aria-busy="true">
        <p className="sr-only">{label}</p>
        <Skeleton className="h-5 w-40" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-full" />
      </CardContent>
    </Card>
  );
}

export function CrmEmpty({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center justify-center px-6 py-12 text-center">
        <p className="text-sm font-medium text-ink">{title}</p>
        <p className="mt-1 max-w-md text-xs leading-relaxed text-ink-subtle">
          {description}
        </p>
        {action ? <div className="mt-4">{action}</div> : null}
      </CardContent>
    </Card>
  );
}
