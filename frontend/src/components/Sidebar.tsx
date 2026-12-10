import {
  LayoutDashboard,
  Library,
  Users,
  FileText,
  UserCog,
  ScaleIcon,
  UserRound,
} from 'lucide-react';
import {
  Sidebar as SidebarPrimitive,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from '@/components/ui/sidebar';
import { cn } from '@/lib/utils';

export type AdminMenu = 'dashboard' | 'knowledgebase' | 'visitors' | 'contracts' | 'admin-users';

const menuItems = [
  { key: 'dashboard' as const, label: 'Dashboard', icon: LayoutDashboard },
  { key: 'knowledgebase' as const, label: 'Knowledgebase', icon: Library },
  { key: 'visitors' as const, label: 'Visitors', icon: Users },
  { key: 'contracts' as const, label: 'Contracts', icon: FileText },
  { key: 'admin-users' as const, label: 'Admin Users', icon: UserCog },
];

interface SidebarProps {
  adminName: string;
  activeMenu: AdminMenu;
  onMenuChange: (menu: AdminMenu) => void;
}

export function Sidebar({ adminName, activeMenu, onMenuChange }: SidebarProps) {
  return (
    <SidebarPrimitive>
      <CollapsedSidebarContent
        adminName={adminName}
        activeMenu={activeMenu}
        onMenuChange={onMenuChange}
      />
    </SidebarPrimitive>
  );
}

function CollapsedSidebarContent({ adminName, activeMenu, onMenuChange }: SidebarProps) {
  const { state } = useSidebar();
  const collapsed = state === 'collapsed';

  return (
    <>
      <SidebarHeader>
        <div className={cn('flex items-center py-2', collapsed ? 'justify-center px-0' : 'gap-2 px-1')}>
          <span className="flex size-8 items-center justify-center rounded-md bg-slate-900 text-white">
            <ScaleIcon className="size-4" />
          </span>
          {!collapsed && <span className="font-semibold tracking-tight text-slate-950">Legal AI Assistant</span>}
        </div>
      </SidebarHeader>
      <SidebarContent>
        <SidebarMenu>
          {menuItems.map(({ key, label, icon: Icon }) => (
            <SidebarMenuItem key={key}>
              <SidebarMenuButton
                type="button"
                isActive={activeMenu === key}
                aria-label={label}
                aria-current={activeMenu === key ? 'page' : undefined}
                onClick={() => onMenuChange(key)}
              >
                <Icon className="size-4" />
                {!collapsed && <span>{label}</span>}
              </SidebarMenuButton>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarContent>
      <SidebarFooter>
        <div className={cn('flex items-center py-2', collapsed ? 'justify-center px-0' : 'gap-3 px-1')}>
          <span className="flex size-8 items-center justify-center rounded-full bg-indigo-100 text-indigo-700">
            <UserRound className="size-4" />
          </span>
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-slate-950">{adminName}</p>
              <p className="text-xs text-slate-500">Logged in</p>
            </div>
          )}
        </div>
      </SidebarFooter>
    </>
  );
}
