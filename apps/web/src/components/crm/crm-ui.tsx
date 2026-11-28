import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { LeadPriority, LeadStage } from "@/lib/api/crm";

const STAGE_TONES: Record<LeadStage, BadgeTone> = {
  new: "neutral",
  contacted: "info",
  qualified: "brand",
  demo_scheduled: "warning",
  proposal: "warning",
  won: "success",
  lost: "danger",
};

const STAGE_LABELS: Record<LeadStage, string> = {
  new: "New",
  contacted: "Contacted",
  qualified: "Qualified",
  demo_scheduled: "Demo Scheduled",
  proposal: "Proposal",
  won: "Won",
  lost: "Lost",
};

const PRIORITY_TONES: Record<LeadPriority, BadgeTone> = {
  low: "neutral",
  medium: "info",
  high: "danger",
};

export const LEAD_STAGES: LeadStage[] = [
  "new",
  "contacted",
  "qualified",
  "demo_scheduled",
  "proposal",
  "won",
  "lost",
];

export function StageBadge({ stage }: { stage: LeadStage }) {
  return <Badge tone={STAGE_TONES[stage]}>{STAGE_LABELS[stage]}</Badge>;
}

export function PriorityBadge({ priority }: { priority: LeadPriority }) {
  return (
    <Badge tone={PRIORITY_TONES[priority]}>
      {priority.charAt(0).toUpperCase() + priority.slice(1)}
    </Badge>
  );
}

export function stageLabel(stage: LeadStage): string {
  return STAGE_LABELS[stage];
}

export function formatValue(value: number | null): string {
  if (value === null) {
    return "—";
  }
  return new Intl.NumberFormat(undefined, {
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
