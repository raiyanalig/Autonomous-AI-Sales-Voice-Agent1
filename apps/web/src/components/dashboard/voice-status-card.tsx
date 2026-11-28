import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { StatusIndicator } from "@/components/ui/status-indicator";

export function VoiceStatusCard() {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Voice service</CardTitle>
          <CardDescription>
            LiveKit, WebRTC and telephony are part of a later milestone.
          </CardDescription>
        </div>
        <Badge tone="neutral">Not connected</Badge>
      </CardHeader>
      <CardContent className="space-y-3">
        <StatusIndicator tone="neutral">No voice provider configured</StatusIndicator>
        <p className="text-sm text-ink-muted">
          Agent availability, active calls and queue health will appear here once
          the voice infrastructure is implemented.
        </p>
      </CardContent>
    </Card>
  );
}
