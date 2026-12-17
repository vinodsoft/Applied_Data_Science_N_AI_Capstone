import { useState } from 'react';
import { LogOutIcon, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useSidebar } from '@/components/ui/sidebar';
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb';
import { FileService } from '@/services/FileService';

interface AdminHeaderProps {
  selectedMenu: string;
}

export function AdminHeader({ selectedMenu }: AdminHeaderProps) {
  const { state, toggleSidebar } = useSidebar();
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogout = async () => {
    if (isLoggingOut) return;

    setIsLoggingOut(true);
    try {
      await FileService.adminLogout();
      localStorage.removeItem('token');
      localStorage.removeItem('admin_id');
      localStorage.removeItem('admin_name');
      sessionStorage.removeItem('admin_active_menu');
      window.location.reload();
    } catch {
      setIsLoggingOut(false);
    }
  };

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4">
      <div className="flex items-center gap-3">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          aria-label={state === 'expanded' ? 'Collapse sidebar' : 'Expand sidebar'}
          title={state === 'expanded' ? 'Collapse sidebar' : 'Expand sidebar'}
          onClick={toggleSidebar}
        >
          {state === 'expanded' ? <PanelLeftClose /> : <PanelLeftOpen />}
        </Button>
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbPage>Administration</BreadcrumbPage>
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>
              <BreadcrumbPage>{selectedMenu}</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
      </div>
      <Button
        type="button"
        size="icon"
        aria-label="Logout"
        title="Logout"
        disabled={isLoggingOut}
        onClick={handleLogout}
      >
        <LogOutIcon />
      </Button>
    </header>
  );
}
