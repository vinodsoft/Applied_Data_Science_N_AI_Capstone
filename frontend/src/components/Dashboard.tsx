import { useEffect, useState } from 'react';
import { AdminHeader } from '@/components/AdminHeader';
import { Sidebar, type AdminMenu } from '@/components/Sidebar';
import { AdminDashboard } from '@/components/AdminDashboard';
import { AdminKnowledgebase } from '@/components/AdminKnowledgebase';
import { AdminVisitors } from '@/components/AdminVisitors';
import { AdminContracts } from '@/components/AdminContracts';
import { AdminUsers } from '@/components/AdminUsers';
import { SidebarProvider } from '@/components/ui/sidebar';

interface DashboardProps {
  adminName: string;
  onLogout: () => void;
}

const ACTIVE_MENU_KEY = 'admin_active_menu';
const ADMIN_MENU_KEYS: AdminMenu[] = ['dashboard', 'knowledgebase', 'visitors', 'contracts', 'admin-users'];

export function Dashboard({ adminName }: DashboardProps) {
  const [activeMenu, setActiveMenu] = useState<AdminMenu>(() => {
    const savedMenu = sessionStorage.getItem(ACTIVE_MENU_KEY);
    return savedMenu && ADMIN_MENU_KEYS.includes(savedMenu as AdminMenu)
      ? (savedMenu as AdminMenu)
      : 'dashboard';
  });

  useEffect(() => {
    sessionStorage.setItem(ACTIVE_MENU_KEY, activeMenu);
  }, [activeMenu]);

  const menuLabels: Record<AdminMenu, string> = {
    dashboard: 'Dashboard',
    knowledgebase: 'Knowledgebase',
    visitors: 'Visitors',
    contracts: 'Contracts',
    'admin-users': 'Admin Users',
  };

  const activeContent = {
    dashboard: <AdminDashboard adminName={adminName} onNavigate={setActiveMenu} />,
    knowledgebase: <AdminKnowledgebase />,
    visitors: <AdminVisitors />,
    contracts: <AdminContracts />,
    'admin-users': <AdminUsers />,
  }[activeMenu];

  return (
    <SidebarProvider className="h-full min-h-0 flex-1 transition-all duration-300 ease-out animate-in fade-in-0">
      <Sidebar
        adminName={adminName}
        activeMenu={activeMenu}
        onMenuChange={setActiveMenu}
      />
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <AdminHeader selectedMenu={menuLabels[activeMenu]} />
        <main className="min-h-0 flex-1 overflow-hidden bg-slate-100 px-6 py-3">
          <div className="mx-auto h-full max-w-8xl">
            {activeContent}
          </div>
        </main>
      </div>
    </SidebarProvider>
  );
}
