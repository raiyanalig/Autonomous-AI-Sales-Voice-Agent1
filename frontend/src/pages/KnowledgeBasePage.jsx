import { useCallback, useEffect, useState } from 'react';
import { BookOpen, RefreshCw, Trash2, Upload } from 'lucide-react';
import {
  deleteKnowledgeDocument,
  listKnowledgeDocuments,
  uploadKnowledgeDocument,
} from '../services/salespilotApi';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

export function KnowledgeBasePage() {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listKnowledgeDocuments();
      setDocs(data.documents || []);
    } catch (err) {
      setError(err?.message || 'Unable to load knowledge documents.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  async function handleFileSelect(e) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await uploadKnowledgeDocument(file);
      await loadDocs();
    } catch (err) {
      setError(err?.message || 'Document upload failed.');
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(id) {
    try {
      await deleteKnowledgeDocument(id);
      await loadDocs();
    } catch (err) {
      setError(err?.message || 'Delete failed.');
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader
          title="Company Knowledge Base (RAG)"
          description="Upload PDF or TXT company docs to ground AI Voice & Chat answers with vector search"
          action={
            <div className="flex items-center gap-2">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-500">
                <Upload className="h-3.5 w-3.5" />
                {uploading ? 'Indexing...' : 'Upload PDF / TXT'}
                <input
                  type="file"
                  accept=".pdf,.txt,application/pdf,text/plain"
                  onChange={handleFileSelect}
                  disabled={uploading}
                  className="hidden"
                />
              </label>
              <Button variant="secondary" size="sm" onClick={loadDocs} disabled={loading}>
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              </Button>
            </div>
          }
        />
        <CardContent>
          {error ? <p className="mb-3 text-xs text-rose-600">{error}</p> : null}
          {docs.length === 0 ? (
            <div className="flex flex-col items-center py-10 text-center text-xs text-slate-500">
              <BookOpen className="mb-2 h-6 w-6 text-slate-400" />
              No documents indexed yet. Upload product brochures, pricing sheets, or FAQs.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {docs.map((doc) => (
                <div key={doc.id} className="flex items-center justify-between py-3 text-sm">
                  <div>
                    <p className="font-medium text-slate-900">{doc.filename}</p>
                    <p className="text-xs text-slate-500">
                      {doc.chunk_count} chunks • Uploaded{' '}
                      {new Date(doc.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge variant="success" label={doc.status} />
                    <Button variant="ghost" size="sm" onClick={() => handleDelete(doc.id)}>
                      <Trash2 className="h-4 w-4 text-rose-600" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
