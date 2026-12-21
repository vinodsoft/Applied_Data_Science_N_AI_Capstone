import { useEffect, useState } from 'react';
import {
  Activity,
  BookOpen,
  Upload,
  Users,
  Cpu,
  Database,
  Eye,
  EyeOff,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  FileService,
  type AdminDashboardData,
} from '@/services/FileService';
import type { AdminMenu } from '@/components/Sidebar';

interface AdminDashboardProps {
  adminName: string;
  onNavigate: (menu: AdminMenu) => void;
}

export function AdminDashboard({ adminName, onNavigate }: AdminDashboardProps) {
  const [dashboard, setDashboard] = useState<AdminDashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [visibleApiKeys, setVisibleApiKeys] = useState<Record<string, boolean>>({});

  useEffect(() => {
    let isMounted = true;

    const loadDashboard = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await FileService.fetchAdminDashboard();
        if (!response.data.success) {
          throw new Error(response.data.message || 'Unable to load dashboard data.');
        }
        if (isMounted) setDashboard(response.data.data);
      } catch (loadError) {
        if (isMounted) {
          setError(loadError instanceof Error ? loadError.message : 'Unable to load dashboard data.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void loadDashboard();
    return () => {
      isMounted = false;
    };
  }, []);

  if (isLoading) {
    return (
      <section className="space-y-4">
        <Card className="border-0 bg-gradient-to-r from-indigo-100 to-violet-100">
          <CardContent className="py-5">
            <div className="h-5 w-48 animate-pulse rounded bg-indigo-300/70" />
          </CardContent>
        </Card>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((index) => (
            <Card key={index}>
              <CardHeader className="flex-row items-center justify-between">
                <div className="size-9 animate-pulse rounded-lg bg-slate-200" />
                <div className="h-4 w-24 animate-pulse rounded bg-slate-200" />
              </CardHeader>
              <CardContent>
                <div className="h-9 w-16 animate-pulse rounded bg-slate-200" />
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {[0, 1].map((index) => (
            <Card key={index}>
              <CardHeader>
                <div className="h-5 w-44 animate-pulse rounded bg-slate-200" />
              </CardHeader>
              <CardContent>
                <div className="h-6 w-48 max-w-full animate-pulse rounded bg-slate-200" />
              </CardContent>
            </Card>
          ))}
        </div>

        <Card>
          <CardHeader>
            <div className="h-5 w-28 animate-pulse rounded bg-slate-200" />
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <div className="w-full min-w-[1000px]">
              <div className="grid grid-cols-[1fr_1fr_240px_1fr_80px] gap-3 border-b border-slate-200 px-3 py-3">
                {[0, 1, 2, 3, 4].map((index) => (
                  <div key={index} className="h-3 w-20 animate-pulse rounded bg-slate-200" />
                ))}
              </div>
              {[0, 1, 2, 3].map((rowIndex) => (
                <div key={rowIndex} className="grid grid-cols-[1fr_1fr_240px_1fr_80px] gap-3 border-b border-slate-100 px-3 py-4 last:border-0">
                  {[0, 1, 2, 3, 4].map((columnIndex) => (
                    <div key={columnIndex} className="h-4 w-full animate-pulse rounded bg-slate-200" />
                  ))}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </section>
    );
  }

  if (error) {
    return (
      <section>
        <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
        <p className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
      </section>
    );
  }

  if (!dashboard) return null;

  const counters: Array<{ label: string; value: number; icon: typeof BookOpen; color: string; menu: AdminMenu }> = [
    { label: 'Knowledgebase', value: dashboard.knowledgebase_count, icon: BookOpen, color: 'text-indigo-600 bg-indigo-50', menu: 'knowledgebase' },
    { label: 'Sessions', value: dashboard.session_count, icon: Activity, color: 'text-blue-600 bg-blue-50', menu: 'visitors' },
    { label: 'Uploads', value: dashboard.upload_count, icon: Upload, color: 'text-emerald-600 bg-emerald-50', menu: 'contracts' },
    { label: 'Admin Users', value: dashboard.users_count, icon: Users, color: 'text-amber-600 bg-amber-50', menu: 'admin-users' },
  ];

  return (
    <section className="space-y-4">
      <Card className="border-0 bg-gradient-to-r from-indigo-100 to-violet-100">
        <CardContent className="py-5">
          <p className="text-lg font-semibold text-slate-800">Welcome, {adminName}.</p>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {counters.map(({ label, value, icon: Icon, color, menu }) => (
          <button
            key={label}
            type="button"
            className="block w-full cursor-pointer text-left"
            onClick={() => onNavigate(menu)}
            aria-label={`Open ${label}`}
          >
            <Card className="transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md">
              <CardHeader className="flex h-9 w-full flex-row items-center justify-between gap-2">
                <span className={`flex size-9 shrink-0 items-center justify-center rounded-lg ${color}`}>
                  <Icon className="size-4" />
                </span>
                <CardTitle className="ml-auto min-w-0 truncate whitespace-nowrap text-right text-sm text-slate-600">{label}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold text-slate-950">{value}</p>
              </CardContent>
            </Card>
          </button>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Cpu className="size-4 text-indigo-600" />
              Active LLM Provider
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xl font-semibold text-slate-950">{dashboard.active_llm_provider || 'Not configured'}</p>
          </CardContent>
        </Card>
        <Card className="transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="size-4 text-indigo-600" />
              Active Embedding Model
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="break-all text-xl font-semibold text-slate-950">
              {dashboard.active_embedding_model || 'Not configured'}
            </p>
          </CardContent>
        </Card>
      </div>

      <Card className="transition-shadow duration-200 hover:shadow-md">
        <CardHeader>
          <CardTitle>LLM Details</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full min-w-[1000px] table-fixed text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2 font-medium">Provider</th>
                <th className="px-3 py-2 font-medium">Base URL</th>
                <th className="w-[240px] px-3 py-2 font-medium">API Key</th>
                <th className="px-3 py-2 font-medium">Default Model</th>
                <th className="w-20 px-3 py-2 font-medium">Active</th>
              </tr>
            </thead>
            <tbody>
              {dashboard.llm.map((llm) => (
                <tr
                  key={llm.provider}
                  className="border-b border-slate-100 transition-colors last:border-0 hover:bg-slate-50"
                >
                  <td className="max-w-0 px-3 py-3">
                    <span className="block truncate font-medium text-slate-950" title={llm.provider}>{llm.provider}</span>
                  </td>
                  <td className="max-w-0 px-3 py-3 text-slate-600">
                    <span className="block truncate" title={llm.base_url || '—'}>{llm.base_url || '—'}</span>
                  </td>
                  <td className="w-[240px] px-3 py-3 text-slate-600">
                    {llm.api_key ? (
                      <div className="flex w-full items-center gap-2">
                        <span
                          className="min-w-0 flex-1 truncate font-mono text-xs"
                          title={visibleApiKeys[llm.provider] ? llm.api_key : 'Hidden API key'}
                        >
                          {visibleApiKeys[llm.provider] ? llm.api_key : '••••••••••••'}
                        </span>
                        <button
                          type="button"
                          className="flex size-7 shrink-0 items-center justify-center rounded-md text-slate-500 transition-colors hover:bg-slate-200 hover:text-slate-900"
                          aria-label={visibleApiKeys[llm.provider] ? `Hide ${llm.provider} API key` : `Show ${llm.provider} API key`}
                          title={visibleApiKeys[llm.provider] ? 'Hide API key' : 'Show API key'}
                          onClick={() => setVisibleApiKeys((current) => ({
                            ...current,
                            [llm.provider]: !current[llm.provider],
                          }))}
                        >
                          {visibleApiKeys[llm.provider] ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                        </button>
                      </div>
                    ) : '—'}
                  </td>
                  <td className="max-w-0 px-3 py-3 text-slate-600">
                    <span className="block truncate" title={llm.default_model || '—'}>{llm.default_model || '—'}</span>
                  </td>
                  <td className="px-3 py-3 text-slate-600 text-center">
                    {llm.provider.toLowerCase() === dashboard.active_llm_provider.toLowerCase() ? 'Yes' : 'No'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </section>
  );
}
