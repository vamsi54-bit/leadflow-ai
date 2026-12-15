import { PanelLeftClose, PanelLeftOpen, Waypoints, X, type LucideIcon } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { primaryNavigation, secondaryNavigation } from '@/config/navigation';
import { cn } from '@/utils/cn';
import { trapTabKey } from '@/utils/focus';
import { Tooltip } from '@/components/ui/Tooltip';
import { useAuth } from '@/auth/auth-context';
import { initials } from '@/utils/format';

function NavItemLink({
  to,
  label,
  icon: Icon,
  end,
  collapsed,
  onNavigate,
}: {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  collapsed: boolean;
  onNavigate: () => void;
}) {
  const link = (
    <NavLink
      to={to}
      end={end}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group flex h-9 w-full items-center gap-2.5 rounded-md text-label transition-colors duration-[120ms]',
          collapsed ? 'justify-center px-0' : 'px-2.5',
          isActive
            ? 'bg-sidebar-active font-medium text-white'
            : 'text-sidebar-ink hover:bg-sidebar-raised hover:text-white',
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={cn(
              'size-4 shrink-0',
              isActive ? 'text-accent-300' : 'text-sidebar-ink-muted group-hover:text-sidebar-ink',
            )}
            strokeWidth={1.75}
          />
          {collapsed ? null : <span className="truncate">{label}</span>}
        </>
      )}
    </NavLink>
  );

  if (!collapsed) return link;
  return (
    <Tooltip content={label} side="right" className="w-full">
      {link}
    </Tooltip>
  );
}

export function Sidebar({
  collapsed,
  onToggleCollapsed,
  mobileOpen,
  onCloseMobile,
  inactive,
}: {
  collapsed: boolean;
  onToggleCollapsed: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  /** True when the drawer is closed below 1024 px. */
  inactive: boolean;
}) {
  const location = useLocation();
  const { user } = useAuth();
  const asideRef = useRef<HTMLElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const workspaceName = user?.organization.display_name ?? 'Workspace';
  const isDemo = user?.organization.is_demo ?? false;

  // Close the mobile drawer whenever the route changes.
  useEffect(() => {
    onCloseMobile();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname]);

  // Move focus into the drawer, close on Escape, and keep Tab inside it.
  useEffect(() => {
    if (!mobileOpen) return;

    closeButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onCloseMobile();
        return;
      }
      trapTabKey(event, asideRef.current);
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [mobileOpen, onCloseMobile]);

  return (
    <>
      {mobileOpen ? (
        <div
          className="fixed inset-0 z-30 bg-[rgb(26_28_33_/_0.45)] lg:hidden"
          onClick={onCloseMobile}
          aria-hidden
        />
      ) : null}

      <aside
        ref={asideRef}
        id="app-sidebar"
        aria-label="Application sidebar"
        aria-hidden={inactive || undefined}
        inert={inactive || undefined}
        className={cn(
          'fixed inset-y-0 left-0 z-40 flex w-[280px] flex-col border-r border-sidebar-border bg-sidebar',
          'transition-[transform,width] duration-[180ms] ease-standard',
          collapsed ? 'lg:w-[68px]' : 'lg:w-[240px]',
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0',
        )}
      >
        <div
          className={cn(
            'flex h-14 shrink-0 items-center gap-2.5 border-b border-sidebar-border',
            collapsed ? 'justify-center px-0' : 'px-3',
          )}
        >
          <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-accent-500 text-white">
            <Waypoints className="size-4" strokeWidth={2} aria-hidden />
          </span>
          {collapsed ? null : (
            <span className="flex min-w-0 items-baseline gap-1.5">
              <span className="truncate text-small font-semibold tracking-tight text-white">
                LeadFlow
              </span>
              <span className="rounded-[4px] border border-sidebar-border px-1 text-[10px] font-medium tracking-wide text-sidebar-ink-muted">
                AI
              </span>
            </span>
          )}
          {mobileOpen ? (
            <button
              ref={closeButtonRef}
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation"
              className="ml-auto inline-flex size-8 items-center justify-center rounded-md text-sidebar-ink-muted hover:bg-sidebar-raised hover:text-white lg:hidden"
            >
              <X className="size-4" strokeWidth={1.75} aria-hidden />
            </button>
          ) : null}
        </div>

        {collapsed ? null : (
          <div className="mx-2 mt-2 rounded-md border border-sidebar-border bg-sidebar-raised px-2.5 py-2">
            <p className="text-[10px] font-medium tracking-[0.08em] text-sidebar-ink-muted uppercase">
              Workspace
            </p>
            <div className="mt-1 flex items-center gap-2">
              <span className="truncate text-label text-sidebar-ink" title={workspaceName}>
                {workspaceName}
              </span>
              {isDemo ? (
                <span className="shrink-0 rounded-[4px] border border-sidebar-border px-1 text-[10px] text-sidebar-ink-muted">
                  Demo
                </span>
              ) : null}
            </div>
          </div>
        )}

        <nav aria-label="Primary" className="flex-1 overflow-y-auto px-2 py-3">
          <ul className="space-y-0.5">
            {primaryNavigation.map((item) => (
              <li key={item.to}>
                <NavItemLink
                  {...item}
                  collapsed={collapsed}
                  onNavigate={onCloseMobile}
                />
              </li>
            ))}
          </ul>

          <div className="my-3 h-px bg-sidebar-border" />

          <ul className="space-y-0.5">
            {secondaryNavigation.map((item) => (
              <li key={item.to}>
                <NavItemLink
                  {...item}
                  collapsed={collapsed}
                  onNavigate={onCloseMobile}
                />
              </li>
            ))}
          </ul>
        </nav>

        <div className="shrink-0 border-t border-sidebar-border p-2">
          <div
            className={cn(
              'flex items-center gap-2.5 rounded-md py-1.5',
              collapsed ? 'justify-center px-0' : 'px-1.5',
            )}
          >
            <span
              className="flex size-7 shrink-0 items-center justify-center rounded-full bg-sidebar-raised text-[11px] font-medium text-sidebar-ink"
              aria-hidden
            >
              {user ? initials(user.name) : '—'}
            </span>
            {collapsed ? null : (
              <span className="min-w-0">
                <span className="block truncate text-label text-sidebar-ink">
                  {user?.name ?? 'Signed out'}
                </span>
                <span className="block truncate text-caption text-sidebar-ink-muted">
                  {user?.email ?? '—'}
                </span>
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={onToggleCollapsed}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-pressed={collapsed}
            className={cn(
              'mt-1 hidden h-8 w-full items-center gap-2 rounded-md text-caption text-sidebar-ink-muted transition-colors hover:bg-sidebar-raised hover:text-sidebar-ink lg:flex',
              collapsed ? 'justify-center px-0' : 'px-2',
            )}
          >
            {collapsed ? (
              <PanelLeftOpen className="size-4" strokeWidth={1.75} aria-hidden />
            ) : (
              <>
                <PanelLeftClose className="size-4" strokeWidth={1.75} aria-hidden />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>
    </>
  );
}
