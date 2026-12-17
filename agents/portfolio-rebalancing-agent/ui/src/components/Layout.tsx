import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { listPortfolios } from '../api';
import type { Portfolio } from '../types';
import {
  LayoutDashboard,
  PieChart,
  RefreshCw,
  Receipt,
  ShieldAlert,
  Activity,
  BarChart3,
  Beaker,
  ClipboardList,
} from 'lucide-react';
import clsx from 'clsx';

interface LayoutProps {
  children: React.ReactNode;
  selectedPortfolioId: string | null;
  onSelectPortfolio: (id: string) => void;
}

const NAV_ITEMS = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/allocation', label: 'Allocation', icon: PieChart },
  { path: '/rebalance', label: 'Rebalance', icon: RefreshCw },
  { path: '/tax', label: 'Tax Harvesting', icon: Receipt },
  { path: '/risk', label: 'Risk Analytics', icon: Activity },
  { path: '/compliance', label: 'Compliance', icon: ShieldAlert },
  { path: '/performance', label: 'Attribution', icon: BarChart3 },
  { path: '/scenarios', label: 'Scenarios', icon: Beaker },
  { path: '/audit', label: 'Audit Log', icon: ClipboardList },
];

export default function Layout({ children, selectedPortfolioId, onSelectPortfolio }: LayoutProps) {
  const location = useLocation();
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);

  useEffect(() => {
    listPortfolios()
      .then((res) => {
        setPortfolios(res.data);
        if (!selectedPortfolioId && res.data.length > 0) {
          onSelectPortfolio(res.data[0].id);
        }
      })
      .catch(() => {});
  }, []);

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 text-white flex flex-col">
        <div className="px-6 py-5 border-b border-gray-700">
          <h1 className="text-lg font-bold tracking-tight">Portfolio Agent</h1>
          <p className="text-xs text-gray-400 mt-1">AI-Powered Rebalancing</p>
        </div>

        {/* Portfolio selector */}
        <div className="px-4 py-3 border-b border-gray-700">
          <label className="text-xs text-gray-400 uppercase tracking-wider">Portfolio</label>
          <select
            className="mt-1 w-full bg-gray-800 text-white text-sm rounded px-2 py-1.5 border border-gray-600 focus:outline-none focus:ring-1 focus:ring-primary-500"
            value={selectedPortfolioId || ''}
            onChange={(e) => onSelectPortfolio(e.target.value)}
          >
            {portfolios.length === 0 && <option value="">No portfolios</option>}
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {/* Navigation */}
        <nav className="flex-1 overflow-y-auto py-3">
          {NAV_ITEMS.map((item) => {
            const isActive = location.pathname === item.path;
            const Icon = item.icon;
            return (
              <Link
                key={item.path}
                to={item.path}
                className={clsx(
                  'flex items-center gap-3 px-5 py-2.5 text-sm transition-colors',
                  isActive
                    ? 'bg-primary-600 text-white'
                    : 'text-gray-300 hover:bg-gray-800 hover:text-white'
                )}
              >
                <Icon size={18} />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="px-5 py-3 border-t border-gray-700 text-xs text-gray-500">
          v1.0.0 &middot; AWS Bedrock
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto bg-gray-50 p-6">{children}</main>
    </div>
  );
}
