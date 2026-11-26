import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { useBackendHealth } from '../../hooks/useBackendHealth';
import { Header } from './Header';
import { Sidebar } from './Sidebar';

const ROUTE_TITLES = {
  '/': 'Business Overview Dashboard',
  '/voice': 'AI Voice Sales Agent',
  '/chat': 'AI Sales Assistant Chat',
  '/customers': 'Customers & Memory',
  '/leads': 'Qualified CRM Leads',
  '/appointments': 'Appointment Scheduling',
  '/conversations': 'Conversations & Summaries',
  '/knowledge': 'Company Knowledge Base (RAG)',
  '/analytics': 'Sales & Sentiment Analytics',
  '/system-status': 'Backend & System Status',
};

export function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();
  const health = useBackendHealth();

  const pageTitle = ROUTE_TITLES[location.pathname] || 'SalesPilot AI';

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          title={pageTitle}
          onOpenMenu={() => setSidebarOpen(true)}
          health={health}
        />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">
            <Outlet context={{ health }} />
          </div>
        </main>
      </div>
    </div>
  );
}
