import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Layers } from 'lucide-react';
import { Card, CardContent } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

const MODULE_INFO = {
  calls: {
    name: 'AI Voice Calls',
    module: 'Module 4+',
    description:
      'Automated inbound and outbound voice conversations powered by Speech-to-Text (STT), Text-to-Speech (TTS), and the AI Sales Agent.',
  },
  leads: {
    name: 'CRM Leads',
    module: 'Module 2+',
    description:
      'Persistent lead profiles, qualification scores, and conversation timelines backed by PostgreSQL and SQLAlchemy.',
  },
  appointments: {
    name: 'Appointments',
    module: 'Module 2+',
    description:
      'Automated discovery call booking, availability checks, and CRM calendar synchronization.',
  },
  'ai-agent': {
    name: 'AI Sales Agent',
    module: 'Module 3+',
    description:
      'Agentic sales reasoning with Retrieval-Augmented Generation (RAG) and pgvector semantic memory.',
  },
};

export function PlannedModulePage() {
  const { moduleKey } = useParams();
  const info = MODULE_INFO[moduleKey] || {
    name: 'Planned Feature',
    module: 'Future Module',
    description:
      'This capability is part of the incremental SalesPilot AI roadmap and is not yet implemented in Module 1.',
  };

  return (
    <Card className="mx-auto max-w-2xl">
      <CardContent className="py-10 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
          <Layers className="h-6 w-6" />
        </div>
        <div className="mt-4 flex justify-center">
          <StatusBadge variant="info" label={`Scheduled for ${info.module}`} />
        </div>
        <h2 className="mt-3 text-xl font-semibold text-slate-900">{info.name}</h2>
        <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">
          {info.description}
        </p>
        <div className="mt-6">
          <Link
            to="/"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <ArrowLeft className="h-4 w-4" />
            Return to Dashboard
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
