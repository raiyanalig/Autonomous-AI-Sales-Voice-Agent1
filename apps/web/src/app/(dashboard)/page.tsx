import { ApiStatusCard } from "@/components/dashboard/api-status-card";
import { OnboardingChecklist } from "@/components/dashboard/onboarding-checklist";
import { VoiceStatusCard } from "@/components/dashboard/voice-status-card";
import { CrmOverviewPanel } from "@/components/crm/crm-overview-panel";
import { Badge } from "@/components/ui/badge";
import { PageHeader } from "@/components/ui/page-header";

export default function OverviewPage() {
  return (
    <div className="space-y-8">
      <PageHeader
        title="Welcome to SalesPilot AI"
        description="Your CRM is live: manage companies, contacts and leads, track the pipeline and record activities. AI calling and deeper analytics arrive in later phases."
        actions={<Badge tone="brand">CRM MVP</Badge>}
      />

      <section aria-labelledby="system-status-heading" className="space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2
            id="system-status-heading"
            className="text-sm font-semibold text-ink"
          >
            System status
          </h2>
          <p className="text-xs text-ink-subtle">
            Shown only where a real integration exists
          </p>
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <ApiStatusCard />
          <VoiceStatusCard />
        </div>
      </section>

      <section aria-labelledby="crm-heading" className="space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="crm-heading" className="text-sm font-semibold text-ink">
            CRM overview
          </h2>
          <p className="text-xs text-ink-subtle">
            Live data for this organization
          </p>
        </div>
        <CrmOverviewPanel />
      </section>

      <OnboardingChecklist />
    </div>
  );
}
