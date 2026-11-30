"use client";

import { useCallback, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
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
import { TextareaField } from "@/components/crm/form-fields";
import { useApiResource } from "@/hooks/use-api-resource";
import {
  analyzeLead,
  createCallAnalysis,
  getLeadIntelligence,
  type CallAnalysis,
  type LeadClassification,
} from "@/lib/api/intelligence";
import { authErrorMessage } from "@/lib/auth/messages";

const CLASS_TONES: Record<LeadClassification, "success" | "warning" | "neutral"> = {
  hot: "success",
  warm: "warning",
  cold: "neutral",
};

const SENTIMENT_TONES: Record<
  CallAnalysis["sentiment"],
  "success" | "info" | "danger"
> = {
  positive: "success",
  neutral: "info",
  negative: "danger",
};

function capitalize(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

export function SalesIntelligenceCard({
  leadId,
  canUpdate,
}: {
  leadId: string;
  canUpdate: boolean;
}) {
  const { getAccessToken } = useAuth();
  const loader = useCallback(
    async (token: string) => (await getLeadIntelligence(token, leadId)).data,
    [leadId],
  );
  const resource = useApiResource(loader);

  const [transcript, setTranscript] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(action: (token: string) => Promise<unknown>) {
    const token = getAccessToken();
    if (!token) {
      return;
    }
    setBusy(true);
    setActionError(null);
    try {
      await action(token);
      await resource.reload();
    } catch (caught) {
      setActionError(authErrorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function submitTranscript(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!transcript.trim()) {
      return;
    }
    await run((token) =>
      createCallAnalysis(token, leadId, { transcript: transcript.trim() }),
    );
    setTranscript("");
  }

  const score = resource.data?.score ?? null;
  const analyses = resource.data?.analyses ?? [];

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>Sales intelligence</CardTitle>
            <CardDescription>
              Explaining lead score, qualification and call analysis.
            </CardDescription>
          </div>
          {score ? (
            <div className="flex items-center gap-2">
              <span className="text-2xl font-semibold tabular-nums text-ink">
                {score.score}
                <span className="text-sm font-normal text-ink-muted">/100</span>
              </span>
              <Badge tone={CLASS_TONES[score.classification]}>
                {capitalize(score.classification)}
              </Badge>
            </div>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-5">
        {resource.error ? <ErrorDisplay message={resource.error} /> : null}
        {actionError ? <ErrorDisplay message={actionError} /> : null}

        {resource.loading && !resource.data ? (
          <p className="text-sm text-ink-muted">Loading intelligence…</p>
        ) : null}

        {score ? (
          <div className="space-y-3">
            <p className="text-sm text-ink">{score.explanation}</p>
            {score.factors && score.factors.length > 0 ? (
              <ul className="space-y-1.5">
                {score.factors.map((factor) => (
                  <li
                    key={factor.label}
                    className="flex items-start justify-between gap-3 text-sm"
                  >
                    <div className="min-w-0">
                      <span className="font-medium text-ink">
                        {factor.label.replace("signal_", "").replace("_", " ")}
                      </span>
                      {!factor.available ? (
                        <Badge tone="neutral" className="ml-2">
                          unknown
                        </Badge>
                      ) : null}
                      <p className="text-xs text-ink-muted">{factor.reason}</p>
                    </div>
                    <span
                      className={
                        factor.points === 0
                          ? "tabular-nums text-ink-muted"
                          : "tabular-nums font-medium text-ink"
                      }
                    >
                      {factor.points > 0 ? `+${factor.points}` : factor.points}
                    </span>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : (
          <p className="text-sm text-ink-muted">
            No score yet. Run an analysis to qualify and score this lead.
          </p>
        )}

        {canUpdate ? (
          <div className="space-y-3 border-t border-line pt-4">
            <Button
              variant="secondary"
              size="sm"
              disabled={busy}
              onClick={() => void run((token) => analyzeLead(token, leadId))}
            >
              {busy ? "Analysing…" : "Analyse now"}
            </Button>

            <form onSubmit={submitTranscript} className="space-y-3">
              <TextareaField
                label="Analyse a call transcript"
                value={transcript}
                onChange={setTranscript}
                rows={4}
                placeholder="Paste a call transcript (English or Hindi) to extract summary, sentiment, objections and next steps."
              />
              <Button type="submit" size="sm" disabled={busy || !transcript.trim()}>
                Analyse transcript
              </Button>
            </form>
          </div>
        ) : null}

        {analyses.length > 0 ? (
          <div className="space-y-3 border-t border-line pt-4">
            <p className="text-sm font-medium text-ink">Analysed calls</p>
            <ul className="space-y-4">
              {analyses.map((analysis) => (
                <li key={analysis.id} className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={SENTIMENT_TONES[analysis.sentiment]}>
                      {capitalize(analysis.sentiment)}
                    </Badge>
                    <Badge tone="neutral">{analysis.intent}</Badge>
                    <span className="text-xs text-ink-subtle">
                      {new Date(analysis.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-sm text-ink">{analysis.summary}</p>
                  {analysis.next_steps && analysis.next_steps.length > 0 ? (
                    <ul className="list-disc pl-5 text-xs text-ink-muted">
                      {analysis.next_steps.map((step) => (
                        <li key={step}>{step}</li>
                      ))}
                    </ul>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
