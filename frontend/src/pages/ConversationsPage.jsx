import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, MessageSquare, RefreshCw } from 'lucide-react';
import {
  completeConversation,
  getConversationDetail,
  listConversations,
} from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

export function ConversationsPage() {
  const [conversations, setConversations] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [completing, setCompleting] = useState(false);

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listConversations(50);
      setConversations(data.conversations || []);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  async function openDetail(id) {
    setLoadingDetail(true);
    try {
      const detail = await getConversationDetail(id);
      setSelected(detail);
    } finally {
      setLoadingDetail(false);
    }
  }

  async function handleComplete(id) {
    setCompleting(true);
    try {
      await completeConversation(id);
      await loadList();
      await openDetail(id);
    } finally {
      setCompleting(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <CardHeader
          title={`Conversations (${conversations.length})`}
          description="Voice & web interaction logs"
          action={
            <Button variant="secondary" size="sm" onClick={loadList} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            </Button>
          }
        />
        <CardContent>
          {conversations.length === 0 ? (
            <div className="flex flex-col items-center py-8 text-center text-xs text-slate-500">
              <MessageSquare className="mb-2 h-6 w-6 text-slate-400" />
              No conversations recorded yet.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {conversations.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => openDetail(c.id)}
                  className={`flex w-full items-center justify-between py-3 text-left text-sm transition hover:bg-slate-50 ${
                    selected?.id === c.id ? 'bg-indigo-50/70 px-2 rounded-lg' : ''
                  }`}
                >
                  <div>
                    <p className="font-medium text-slate-900">{c.customer_name}</p>
                    <p className="text-xs text-slate-500">
                      {c.channel} • {c.language || 'en'} • {c.message_count} turns
                    </p>
                  </div>
                  <StatusBadge
                    variant={c.status === 'COMPLETED' ? 'success' : 'info'}
                    label={c.status}
                  />
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="lg:col-span-3">
        <CardHeader
          title="Transcript & Call Summary"
          description={selected ? `${selected.customer_name} (${selected.channel})` : 'Select a conversation'}
          action={
            selected && selected.status === 'ACTIVE' ? (
              <Button
                size="sm"
                onClick={() => handleComplete(selected.id)}
                disabled={completing}
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                {completing ? 'Summarizing...' : 'Complete & Summarize'}
              </Button>
            ) : null
          }
        />
        <CardContent className="space-y-4">
          {!selected ? (
            <p className="text-xs text-slate-500">Pick any conversation from the list.</p>
          ) : loadingDetail ? (
            <p className="text-xs text-slate-500">Loading transcript...</p>
          ) : (
            <>
              {selected.escalated_to_human ? (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  Escalated to Human: {selected.escalation_reason || 'Requested human agent'}
                </div>
              ) : null}
              <div className="max-h-72 space-y-2.5 overflow-y-auto rounded-lg bg-slate-50 p-3">
                {selected.messages.map((m) => (
                  <div key={m.id} className="rounded-lg bg-white p-2.5 text-xs shadow-2xs">
                    <span className="font-semibold text-indigo-700">{m.role}: </span>
                    <span className="text-slate-800">{m.content}</span>
                  </div>
                ))}
              </div>
              {selected.call_summary ? (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-3.5 text-xs text-slate-800 space-y-1.5">
                  <p className="font-semibold text-emerald-900">Call Summary</p>
                  <p>{selected.call_summary.summary}</p>
                  <p className="text-slate-600">
                    Sentiment: {selected.call_summary.sentiment || '—'} • Lead Score:{' '}
                    {selected.call_summary.lead_score ?? '—'} • Next Action:{' '}
                    {selected.call_summary.recommended_action || '—'}
                  </p>
                </div>
              ) : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
