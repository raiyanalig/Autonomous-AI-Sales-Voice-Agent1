import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InboxIcon } from "@/components/ui/icons";

export function RecentActivity() {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>Recent activity</CardTitle>
        <Badge tone="neutral">Empty</Badge>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col items-center justify-center rounded-control border border-dashed border-line px-6 py-10 text-center">
          <span className="flex size-10 items-center justify-center rounded-full bg-surface-muted text-ink-subtle">
            <InboxIcon className="size-5" />
          </span>
          <p className="mt-4 text-sm font-medium text-ink">No activity yet</p>
          <p className="mt-1 max-w-sm text-xs leading-relaxed text-ink-subtle">
            Calls, qualified leads and booked demonstrations will appear here once
            those modules are implemented. Nothing is simulated on this page.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
