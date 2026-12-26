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
    <header className="flex h-12 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-2 sm:h-14 sm:px-4">
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="hidden md:inline-flex"
          aria-label={state === 'expanded' ? 'Collapse sidebar' : 'Expand sidebar'}
          title={state === 'expanded' ? 'Collapse sidebar' : 'Expand sidebar'}
          onClick={toggleSidebar}
        >
          {state === 'expanded' ? <PanelLeftClose /> : <PanelLeftOpen />}
        </Button>
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbPage className="hidden sm:inline">Administration</BreadcrumbPage>
            </BreadcrumbItem>
            <BreadcrumbSeparator className="hidden sm:flex" />
            <BreadcrumbItem>
              <BreadcrumbPage className="truncate">{selectedMenu}</BreadcrumbPage>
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
