import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckIcon, ClockIcon } from "@/components/ui/icons";
import { cn } from "@/lib/utils/cn";

interface ChecklistItem {
  label: string;
  detail: string;
  state: "ready" | "planned";
}

const ITEMS: readonly ChecklistItem[] = [
  {
    label: "Backend API and dashboard foundation",
    detail: "FastAPI service, typed API client and live health check.",
    state: "ready",
  },
  {
    label: "Local development environment",
    detail: "uv, npm and Docker Compose definitions for both services.",
    state: "ready",
  },
  {
    label: "Authentication and organizations",
    detail: "Sign-in, tenants and role-based access.",
    state: "planned",
  },
  {
    label: "Leads, calls and appointment booking",
    detail: "The core demo-booking workflow and CRM integration.",
    state: "planned",
  },
  {
    label: "AI voice agent and LiveKit",
    detail: "Speech pipeline, qualification and human takeover.",
    state: "planned",
  },
];

export function OnboardingChecklist() {
  const readyCount = ITEMS.filter((item) => item.state === "ready").length;

  return (
    <Card className="h-full">
      <CardHeader>
        <div>
          <CardTitle>Getting started</CardTitle>
          <p className="mt-1 text-xs text-ink-subtle">
            This release is the Phase 2 foundation. Business modules are
            intentionally not implemented yet.
          </p>
        </div>
        <Badge tone="brand">
          {readyCount}/{ITEMS.length} ready
        </Badge>
      </CardHeader>
      <CardContent>
        <ol className="space-y-4">
          {ITEMS.map((item) => {
            const ready = item.state === "ready";
            return (
              <li key={item.label} className="flex gap-3">
                <span
                  aria-hidden="true"
                  className={cn(
                    "mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border",
                    ready
                      ? "border-success-soft bg-success-soft text-success"
                      : "border-line bg-surface-muted text-ink-subtle",
                  )}
                >
                  {ready ? (
                    <CheckIcon className="size-3.5" />
                  ) : (
                    <ClockIcon className="size-3.5" />
                  )}
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-medium text-ink">{item.label}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-ink-subtle">
                    {item.detail}
                  </p>
                </div>
                <span
                  className={cn(
                    "ml-auto shrink-0 self-start text-[10px] font-medium uppercase tracking-wide",
                    ready ? "text-success" : "text-ink-subtle",
                  )}
                >
                  {ready ? "Ready" : "Planned"}
                </span>
              </li>
            );
          })}
        </ol>
      </CardContent>
    </Card>
  );
}
