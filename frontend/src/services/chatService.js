import { apiRequest } from './apiClient';

/**
 * Send a customer message to POST /api/v1/chat and return the AI response.
 * Uses a 35s timeout to accommodate real external LLM latency.
 *
 * @param {{ conversationId?: string | null, message: string, signal?: AbortSignal }} params
 */
export async function sendChatMessage({ conversationId = null, message, signal }) {
  return apiRequest('/api/v1/chat', {
    method: 'POST',
    timeoutMs: 35000,
    signal,
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
      include_structured_output: true,
    }),
  });
}
