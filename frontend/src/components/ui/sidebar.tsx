import * as React from 'react';
import { cn } from '@/lib/utils';

interface SidebarContextProps {
  state: 'expanded' | 'collapsed';
  open: boolean;
  toggleSidebar: () => void;
}

const SidebarContext = React.createContext<SidebarContextProps | null>(null);

function useSidebar() {
  const context = React.useContext(SidebarContext);
  if (!context) throw new Error('useSidebar must be used within a SidebarProvider.');
  return context;
}

function SidebarProvider({ className, children, ...props }: React.ComponentProps<'div'>) {
  const [open, setOpen] = React.useState(true);
  const state = open ? 'expanded' : 'collapsed';
  const toggleSidebar = React.useCallback(() => setOpen((value) => !value), []);

  return (
    <SidebarContext.Provider value={{ state, open, toggleSidebar }}>
      <div
        data-slot="sidebar-wrapper"
        data-state={state}
        className={cn('group/sidebar-wrapper flex h-full min-h-0 w-full', className)}
        {...props}
      >
        {children}
      </div>
    </SidebarContext.Provider>
  );
}

function Sidebar({ className, children, ...props }: React.ComponentProps<'aside'>) {
  const { state } = useSidebar();
  return (
    <aside
      data-slot="sidebar"
      data-state={state}
      className={cn(
        'flex h-full min-h-0 shrink-0 self-stretch flex-col border-r border-slate-200 bg-white transition-[width] duration-200 max-md:!h-auto max-md:!w-full max-md:flex-row max-md:border-r-0 max-md:border-b md:h-full',
        state === 'expanded' ? 'w-64' : 'w-16',
        className,
      )}
      {...props}
    >
      {children}
    </aside>
  );
}

function SidebarHeader({ className, ...props }: React.ComponentProps<'div'>) {
  return <div data-slot="sidebar-header" className={cn('flex flex-col gap-2 p-3 max-md:hidden', className)} {...props} />;
}

function SidebarContent({ className, ...props }: React.ComponentProps<'div'>) {
  return <div data-slot="sidebar-content" className={cn('flex flex-1 flex-col gap-2 overflow-auto p-3 max-md:min-w-0 max-md:flex-row max-md:overflow-x-auto max-md:overflow-y-hidden max-md:p-2', className)} {...props} />;
}

function SidebarFooter({ className, ...props }: React.ComponentProps<'div'>) {
  return <div data-slot="sidebar-footer" className={cn('mt-auto flex flex-col gap-2 border-t border-slate-200 p-3 max-md:hidden', className)} {...props} />;
}

function SidebarMenu({ className, ...props }: React.ComponentProps<'ul'>) {
  return <ul data-slot="sidebar-menu" className={cn('flex flex-col gap-1 max-md:w-max max-md:flex-row', className)} {...props} />;
}

function SidebarMenuItem({ className, ...props }: React.ComponentProps<'li'>) {
  return <li data-slot="sidebar-menu-item" className={cn('group/menu-item max-md:shrink-0', className)} {...props} />;
}

function SidebarMenuButton({ className, isActive, ...props }: React.ComponentProps<'button'> & { isActive?: boolean }) {
  const { state } = useSidebar();
  return (
    <button
      data-slot="sidebar-menu-button"
      data-active={isActive ? 'true' : 'false'}
      title={state === 'collapsed' ? props['aria-label'] : undefined}
      className={cn(
        'flex w-full items-center rounded-md text-sm font-medium text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-950',
        'data-[active=true]:bg-slate-100 data-[active=true]:text-slate-950',
        state === 'expanded' ? 'gap-3 px-3 py-2' : 'justify-center px-2 py-2.5',
        'max-md:w-auto max-md:justify-start max-md:whitespace-nowrap max-md:px-3',
        className,
      )}
      {...props}
    />
  );
}

export {
  SidebarProvider,
  useSidebar,
  Sidebar,
  SidebarHeader,
  SidebarContent,
  SidebarFooter,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
};
