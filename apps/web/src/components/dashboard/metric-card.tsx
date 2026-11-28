import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export interface MetricCardProps {
  title: string;
  description: string;
}

export function MetricCard({ title, description }: MetricCardProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <Badge tone="neutral">No data</Badge>
      </CardHeader>
      <CardContent>
        <p
          aria-label={`${title}: not yet available`}
          className="text-3xl font-semibold tracking-tight text-ink-subtle"
        >
          —
        </p>
        <p className="mt-2 text-xs text-ink-subtle">{description}</p>
        <p className="mt-3 text-xs font-medium text-ink-muted">Not yet implemented</p>
      </CardContent>
    </Card>
  );
}
