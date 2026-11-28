"use client";

import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorDisplay } from "@/components/ui/error-display";
import { RefreshIcon } from "@/components/ui/icons";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { env } from "@/config/env";
import { useApiHealth } from "@/hooks/use-api-health";

function formatCheckedAt(value: string | null): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function DetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <dt className="text-xs text-ink-subtle">{label}</dt>
      <dd className="min-w-0 truncate text-right text-xs font-medium text-ink-muted">
        {children}
      </dd>
    </div>
  );
}

export function ApiStatusCard() {
  const { state, retry } = useApiHealth();
  const isLoading = state.status === "loading";
  const isConnected = state.status === "connected";

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>API connection</CardTitle>
          <CardDescription>
            Live check against <span className="font-mono">/api/v1/health/live</span>.
          </CardDescription>
        </div>
        {isLoading ? (
          <Badge tone="info">Checking</Badge>
        ) : isConnected ? (
          <Badge tone="success">Connected</Badge>
        ) : (
          <Badge tone="danger">Unavailable</Badge>
        )}
      </CardHeader>

      <CardContent className="space-y-4">
        {isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-4 w-44" />
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-4 w-56" />
          </div>
        ) : null}

        {isConnected ? (
          <>
            <StatusIndicator tone="success">Backend responded</StatusIndicator>
            <dl className="space-y-2">
              <DetailRow label="Service">{state.service ?? "—"}</DetailRow>
              <DetailRow label="Latency">
                {state.latencyMs === null ? "—" : `${state.latencyMs} ms`}
              </DetailRow>
              <DetailRow label="Request ID">
                <span className="font-mono" title={state.requestId ?? undefined}>
                  {state.requestId ?? "not returned"}
                </span>
              </DetailRow>
              <DetailRow label="Checked at">{formatCheckedAt(state.checkedAt)}</DetailRow>
            </dl>
          </>
        ) : null}

        {state.status === "unavailable" ? (
          <ErrorDisplay
            message={state.errorMessage ?? "The API could not be reached."}
            requestId={state.requestId}
          />
        ) : null}

        <div className="flex items-center justify-between gap-3 border-t border-line pt-4">
          <p className="truncate font-mono text-xs text-ink-subtle" title={env.apiBaseUrl}>
            {env.apiBaseUrl}
          </p>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void retry()}
            disabled={isLoading}
          >
            <RefreshIcon className="size-3.5" />
            {isLoading ? "Checking…" : "Check again"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
