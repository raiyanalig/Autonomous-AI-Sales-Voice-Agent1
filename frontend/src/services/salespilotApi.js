import { apiBlobRequest, apiRequest } from './apiClient';

// --- Dashboard & Analytics ---
export function getDashboardOverview() {
  return apiRequest('/api/v1/dashboard/overview', { timeoutMs: 12000 });
}

// --- Voice AI (STT / TTS / Agent) ---
export function getVoiceCapabilities() {
  return apiRequest('/api/v1/voice/voices', { timeoutMs: 8000 });
}

export function transcribeAudio({ audioBlob, filename = 'recording.webm', language = 'auto', signal }) {
  const form = new FormData();
  form.append('audio', audioBlob, filename);
  form.append('language', language);
  return apiRequest('/api/v1/voice/transcribe', {
    method: 'POST',
    body: form,
    timeoutMs: 45000,
    signal,
  });
}

export function synthesizeSpeech({ text, language = 'en', voiceId = null, signal }) {
  return apiBlobRequest('/api/v1/voice/synthesize', {
    method: 'POST',
    timeoutMs: 45000,
    signal,
    body: JSON.stringify({
      text,
      language,
      ...(voiceId ? { voice_id: voiceId } : {}),
    }),
  });
}

export function sendAgentChat({
  conversationId = null,
  customerId = null,
  message,
  language = 'auto',
  turnId = null,
  channel = 'VOICE',
  endConversation = false,
  signal,
}) {
  return apiRequest('/api/v1/agent/chat', {
    method: 'POST',
    timeoutMs: 45000,
    signal,
    body: JSON.stringify({
      conversation_id: conversationId,
      customer_id: customerId,
      message,
      language,
      turn_id: turnId,
      channel,
      end_conversation: endConversation,
    }),
  });
}

// --- Customers & Memory ---
export function listCustomers() {
  return apiRequest('/api/v1/customers', { timeoutMs: 10000 });
}

export function createCustomer(payload) {
  return apiRequest('/api/v1/demo/customers', {
    method: 'POST',
    timeoutMs: 10000,
    body: JSON.stringify(payload),
  });
}

export function getCustomerMemories(customerId) {
  return apiRequest(`/api/v1/customers/${customerId}/memory`, { timeoutMs: 10000 });
}

export function deleteCustomerMemories(customerId) {
  return apiRequest(`/api/v1/customers/${customerId}/memory`, {
    method: 'DELETE',
    timeoutMs: 10000,
  });
}

// --- Leads ---
export function listLeads(status = null) {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return apiRequest(`/api/v1/leads${qs}`, { timeoutMs: 10000 });
}

// --- Appointments ---
export function listAppointments(status = null) {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return apiRequest(`/api/v1/appointments${qs}`, { timeoutMs: 10000 });
}

export function checkAppointmentAvailability(payload) {
  return apiRequest('/api/v1/appointments/check-availability', {
    method: 'POST',
    timeoutMs: 10000,
    body: JSON.stringify(payload),
  });
}

export function createAppointment(payload) {
  return apiRequest('/api/v1/appointments', {
    method: 'POST',
    timeoutMs: 10000,
    body: JSON.stringify(payload),
  });
}

export function updateAppointment(appointmentId, payload) {
  return apiRequest(`/api/v1/appointments/${appointmentId}`, {
    method: 'PATCH',
    timeoutMs: 10000,
    body: JSON.stringify(payload),
  });
}

// --- Conversations & Call Summaries ---
export function listConversations(limit = 50) {
  return apiRequest(`/api/v1/conversations?limit=${limit}`, { timeoutMs: 10000 });
}

export function getConversationDetail(conversationId) {
  return apiRequest(`/api/v1/conversations/${conversationId}`, { timeoutMs: 10000 });
}

export async function completeConversation(conversationId) {
  await apiRequest(`/api/v1/conversations/${conversationId}/complete`, {
    method: 'POST',
    timeoutMs: 35000,
  });
  return apiRequest(`/api/v1/conversations/${conversationId}/summary`, {
    timeoutMs: 15000,
  });
}

// --- Knowledge Base (RAG) ---
export function listKnowledgeDocuments() {
  return apiRequest('/api/v1/knowledge/documents', { timeoutMs: 10000 });
}

export function uploadKnowledgeDocument(file) {
  const form = new FormData();
  form.append('file', file);
  return apiRequest('/api/v1/knowledge/upload', {
    method: 'POST',
    body: form,
    timeoutMs: 45000,
  });
}

export function deleteKnowledgeDocument(documentId) {
  return apiRequest(`/api/v1/knowledge/documents/${documentId}`, {
    method: 'DELETE',
    timeoutMs: 10000,
  });
}
