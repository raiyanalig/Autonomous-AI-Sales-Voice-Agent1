import { NavLink } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  CalendarCheck,
  LayoutDashboard,
  MessageSquare,
  Mic,
  Target,
  Users,
  X,
} from 'lucide-react';

const PRIMARY_NAV = [
  {
    to: '/',
    label: 'Dashboard',
    icon: LayoutDashboard,
    end: true,
  },
  {
    to: '/voice',
    label: 'AI Voice Agent',
    icon: Mic,
  },
  {
    to: '/chat',
    label: 'AI Sales Chat',
    icon: Bot,
  },
  {
    to: '/customers',
    label: 'Customers',
    icon: Users,
  },
  {
    to: '/leads',
    label: 'Leads',
    icon: Target,
  },
  {
    to: '/appointments',
    label: 'Appointments',
    icon: CalendarCheck,
  },
  {
    to: '/conversations',
    label: 'Conversations',
    icon: MessageSquare,
  },
  {
    to: '/knowledge',
    label: 'Knowledge Base',
    icon: BookOpen,
  },
  {
    to: '/analytics',
    label: 'Analytics',
    icon: BarChart3,
  },
];

const SYSTEM_NAV = [
  {
    to: '/system-status',
    label: 'System Status',
    icon: Activity,
  },
];

function NavItem({ item, onNavigate }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        `group flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
          isActive
            ? 'bg-indigo-600/15 text-white ring-1 ring-indigo-500/30'
            : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
        }`
      }
    >
      <span className="flex items-center gap-3">
        <Icon className="h-4 w-4 shrink-0 text-slate-400 group-hover:text-indigo-300" />
        <span>{item.label}</span>
      </span>
      {item.moduleTag ? (
        <span className="rounded-md bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
          {item.moduleTag}
        </span>
      ) : null}
    </NavLink>
  );
}

export function Sidebar({ isOpen, onClose }) {
  const sidebarBody = (
    <div className="flex h-full flex-col bg-slate-900 text-slate-100">
      {/* Brand */}
      <div className="flex h-16 items-center justify-between border-b border-slate-800 px-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white shadow-xs">
            SP
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-white">
              SalesPilot AI
            </p>
            <p className="text-[11px] text-slate-400">Intelligent CRM</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
          aria-label="Close navigation menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
        <div>
          <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>
          <div className="mt-2 space-y-1">
            {PRIMARY_NAV.map((item) => (
              <NavItem key={item.to} item={item} onNavigate={onClose} />
            ))}
          </div>
        </div>

        <div>
          <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            System
          </p>
          <div className="mt-2 space-y-1">
            {SYSTEM_NAV.map((item) => (
              <NavItem key={item.to} item={item} onNavigate={onClose} />
            ))}
          </div>
        </div>
      </nav>

      {/* Module Indicator */}
      <div className="border-t border-slate-800 p-4">
        <div className="rounded-lg bg-slate-800/70 p-3">
          <p className="text-xs font-medium text-slate-200">Module 8: Voice &amp; CRM</p>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
            Multilingual Voice AI, RAG, Tool Calling &amp; Live Dashboard active.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 lg:block">
        {sidebarBody}
      </aside>

      {/* Mobile slide-over drawer */}
      {isOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[80vw] shrink-0 shadow-xl">
            {sidebarBody}
          </aside>
        </div>
      ) : null}
    </>
  );
}
