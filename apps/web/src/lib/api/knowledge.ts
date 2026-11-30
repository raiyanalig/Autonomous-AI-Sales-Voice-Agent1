import { apiRequest, type ApiResponse } from "@/lib/api/client";

export type KnowledgeDocumentStatus =
  | "uploaded"
  | "processing"
  | "ready"
  | "error"
  | "deleted";

export interface KnowledgeDocument {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: KnowledgeDocumentStatus;
  chunk_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocumentList {
  items: KnowledgeDocument[];
  total: number;
}

export interface RetrievedSource {
  document_id: string;
  source_filename: string;
  source_page: number | null;
  content: string;
  score: number;
}

export interface KnowledgeSearchResponse {
  query: string;
  items: RetrievedSource[];
  total: number;
}

/** List the organization's knowledge documents. */
export function listKnowledgeDocuments(
  accessToken: string,
): Promise<ApiResponse<KnowledgeDocumentList>> {
  return apiRequest<KnowledgeDocumentList>("/api/v1/knowledge", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

/** Upload a PDF/DOCX/TXT document; the API extracts, chunks and embeds it. */
export function uploadKnowledgeDocument(
  accessToken: string,
  file: File,
): Promise<ApiResponse<KnowledgeDocument>> {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest<KnowledgeDocument>("/api/v1/knowledge/upload", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: formData,
  });
}

/** Mark a knowledge document (and its chunks) deleted. */
export function deleteKnowledgeDocument(
  accessToken: string,
  documentId: string,
): Promise<ApiResponse<null>> {
  return apiRequest<null>(`/api/v1/knowledge/${documentId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

/** Semantic search over the organization's knowledge base. */
export function searchKnowledge(
  accessToken: string,
  query: string,
  topK: number,
): Promise<ApiResponse<KnowledgeSearchResponse>> {
  return apiRequest<KnowledgeSearchResponse>("/api/v1/knowledge/search", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: { query, top_k: topK },
  });
}
