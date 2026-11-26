import { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Bot,
  Loader2,
  MessageSquarePlus,
  RotateCcw,
  Send,
  User,
  UserCheck,
} from 'lucide-react';
import { sendChatMessage } from '../services/chatService';
import { Button } from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

export function ChatPage() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [conversationId, setConversationId] = useState(null);
  const [isSending, setIsSending] = useState(false);
  const [errorState, setErrorState] = useState(null); // { message, failedText }
  const [lastMeta, setLastMeta] = useState(null); // { provider, model, isMock }

  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  async function submitMessage(textToSend, { appendUserBubble = true } = {}) {
    const trimmed = textToSend.trim();
    if (!trimmed || isSending) return;

    setErrorState(null);
    setIsSending(true);

    if (appendUserBubble) {
      setMessages((prev) => [
        ...prev,
        {
          id: `user-${Date.now()}`,
          role: 'user',
          content: trimmed,
        },
      ]);
      setInput('');
    }

    try {
      const data = await sendChatMessage({
        conversationId,
        message: trimmed,
      });

      setConversationId(data.conversation_id);
      setLastMeta({
        provider: data.provider,
        model: data.model,
        isMock: Boolean(data.is_mock),
      });

      setMessages((prev) => [
        ...prev,
        {
          id: `assistant-${Date.now()}`,
          role: 'assistant',
          content: data.response,
          detectedIntent: data.detected_intent,
          requiresHumanAssistance: Boolean(data.requires_human_assistance),
          isMock: Boolean(data.is_mock),
        },
      ]);
    } catch (error) {
      // Preserve conversation_id returned in retryable backend errors so retrying
      // reuses the stored user message without creating duplicates.
      const serverConversationId = error?.details?.details?.conversation_id;
      if (serverConversationId && !conversationId) {
        setConversationId(serverConversationId);
      }

      setErrorState({
        message:
          error?.message ||
          'Unable to reach the AI assistant. You can retry your message.',
        failedText: trimmed,
      });
    } finally {
      setIsSending(false);
    }
  }

  function handleFormSubmit(event) {
    event.preventDefault();
    submitMessage(input, { appendUserBubble: true });
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submitMessage(input, { appendUserBubble: true });
    }
  }

  function handleRetry() {
    if (!errorState?.failedText || isSending) return;
    submitMessage(errorState.failedText, { appendUserBubble: false });
  }

  function handleNewConversation() {
    if (isSending) return;
    setMessages([]);
    setConversationId(null);
    setErrorState(null);
    setLastMeta(null);
    setInput('');
  }

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <Card className="flex h-[calc(100vh-11rem)] min-h-[500px] flex-col overflow-hidden">
        <CardHeader
          title="AI Sales Assistant"
          description={
            conversationId
              ? `Conversation ID: ${conversationId}`
              : 'Start a new conversation with the SalesPilot AI representative.'
          }
          action={
            <div className="flex flex-wrap items-center gap-2">
              {lastMeta ? (
                <StatusBadge
                  variant={lastMeta.isMock ? 'warning' : 'info'}
                  label={
                    lastMeta.isMock
                      ? 'Mock Mode (Dev Only)'
                      : `${lastMeta.provider} • ${lastMeta.model}`
                  }
                />
              ) : null}
              <Button
                variant="secondary"
                size="sm"
                onClick={handleNewConversation}
                disabled={isSending}
              >
                <MessageSquarePlus className="h-3.5 w-3.5" />
                New Conversation
              </Button>
            </div>
          }
        />

        {/* Scrollable Chat History */}
        <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/70 px-6 py-5">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <Bot className="h-6 w-6" />
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900">
                SalesPilot AI Sales Assistant
              </h3>
              <p className="mt-1.5 max-w-md text-sm text-slate-500">
                Ask about how SalesPilot AI can help your sales workflow, describe your
                company requirements, or request a human sales specialist.
              </p>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === 'user';
              return (
                <div
                  key={msg.id}
                  className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                >
                  {!isUser ? (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
                      <Bot className="h-4 w-4" />
                    </div>
                  ) : null}

                  <div
                    className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-xs ${
                      isUser
                        ? 'bg-indigo-600 text-white'
                        : 'border border-slate-200 bg-white text-slate-800'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{msg.content}</p>

                    {!isUser && (msg.detectedIntent || msg.requiresHumanAssistance) ? (
                      <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2">
                        {msg.detectedIntent ? (
                          <StatusBadge
                            variant="neutral"
                            label={`Intent: ${msg.detectedIntent}`}
                          />
                        ) : null}
                        {msg.requiresHumanAssistance ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 ring-1 ring-inset ring-amber-600/20">
                            <UserCheck className="h-3 w-3" />
                            Human Specialist Recommended
                          </span>
                        ) : null}
                      </div>
                    ) : null}
                  </div>

                  {isUser ? (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-700">
                      <User className="h-4 w-4" />
                    </div>
                  ) : null}
                </div>
              );
            })
          )}

          {isSending ? (
            <div className="flex items-start gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
                <Bot className="h-4 w-4" />
              </div>
              <div className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-xs">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                <span>SalesPilot AI is thinking...</span>
              </div>
            </div>
          ) : null}

          <div ref={messagesEndRef} />
        </div>

        {/* Error Feedback Bar */}
        {errorState ? (
          <div className="flex flex-col justify-between gap-2 border-t border-rose-200 bg-rose-50 px-6 py-3 sm:flex-row sm:items-center">
            <div className="flex items-start gap-2 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
              <span>{errorState.message}</span>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={handleRetry}
              disabled={isSending}
              className="shrink-0"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        ) : null}

        {/* Message Input */}
        <form
          onSubmit={handleFormSubmit}
          className="border-t border-slate-200 bg-white px-4 py-3 sm:px-6"
        >
          <div className="flex items-end gap-3">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type your message to SalesPilot AI... (Enter to send, Shift+Enter for new line)"
              disabled={isSending}
              className="block w-full resize-none rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:bg-slate-50"
            />
            <Button
              type="submit"
              variant="primary"
              disabled={isSending || !input.trim()}
              className="h-10 shrink-0 px-4"
            >
              {isSending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              <span>Send</span>
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
