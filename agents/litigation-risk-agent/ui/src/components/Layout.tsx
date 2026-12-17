import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';

interface LayoutProps {
  children: React.ReactNode;
  user: any;
  onLogout: () => void;
}

const NAV_ITEMS = [
  { path: '/portfolio', label: 'Portfolio Dashboard', icon: 'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6' },
  { path: '/cases/new', label: 'New Case', icon: 'M12 6v6m0 0v6m0-6h6m-6 0H6' },
  { path: '/audit', label: 'Audit Log', icon: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2' },
];

export default function Layout({ children, user, onLogout }: LayoutProps) {
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(true);

  return (
    <div className="min-h-screen flex">
      {/* Sidebar */}
      <aside className={`${sidebarOpen ? 'w-64' : 'w-16'} bg-slate-800 text-white transition-all duration-200 flex flex-col`}>
        <div className="p-4 border-b border-slate-700">
          <h1 className={`font-bold ${sidebarOpen ? 'text-lg' : 'text-xs text-center'}`}>
            {sidebarOpen ? 'Litigation Risk AI' : 'LR'}
          </h1>
        </div>
        <nav className="flex-1 p-2 space-y-1">
          {NAV_ITEMS.map((item) => (
            <Link key={item.path} to={item.path}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                location.pathname === item.path ? 'bg-blue-600 text-white' : 'text-slate-300 hover:bg-slate-700'
              }`}>
              <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={item.icon} />
              </svg>
              {sidebarOpen && <span>{item.label}</span>}
            </Link>
          ))}
        </nav>
        <div className="p-4 border-t border-slate-700">
          {sidebarOpen && user && (
            <div className="mb-2">
              <div className="text-sm font-medium">{user.username}</div>
              <div className="text-xs text-slate-400 capitalize">{user.role?.replace('_', ' ')}</div>
            </div>
          )}
          <div className="flex gap-2">
            <button onClick={() => setSidebarOpen(!sidebarOpen)}
              className="text-xs text-slate-400 hover:text-white">
              {sidebarOpen ? 'Collapse' : 'Expand'}
            </button>
            {sidebarOpen && (
              <button onClick={onLogout} className="text-xs text-red-400 hover:text-red-300 ml-auto">
                Logout
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto">
        <div className="p-6 max-w-7xl mx-auto">
          {children}
        </div>
      </main>
    </div>
  );
}
