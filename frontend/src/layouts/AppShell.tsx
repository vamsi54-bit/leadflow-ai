import { useEffect, useRef, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from '@/components/shell/Sidebar';
import { Topbar } from '@/components/shell/Topbar';
import { cn } from '@/utils/cn';

const STORAGE_KEY = 'leadflow.sidebar.collapsed';
const DESKTOP_QUERY = '(min-width: 1024px)';

function matchesDesktop(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(DESKTOP_QUERY).matches;
}

export function AppShell() {
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(STORAGE_KEY) === '1';
    } catch {
      return false;
    }
  });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isDesktop, setIsDesktop] = useState(matchesDesktop);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const wasMobileOpen = useRef(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, collapsed ? '1' : '0');
    } catch {
      // Storage can be blocked; the sidebar still works for this session.
    }
  }, [collapsed]);

  // Track the breakpoint in JS as well as CSS, so the off-canvas drawer can be
  // removed from the tab order and the accessibility tree while it is closed.
  useEffect(() => {
    const query = window.matchMedia(DESKTOP_QUERY);
    const handleChange = (event: MediaQueryListEvent) => setIsDesktop(event.matches);
    query.addEventListener('change', handleChange);
    return () => query.removeEventListener('change', handleChange);
  }, []);

  // Growing past the desktop breakpoint removes the drawer and its scroll lock.
  useEffect(() => {
    if (isDesktop) setMobileOpen(false);
  }, [isDesktop]);

  // Return focus to the menu button after an explicit drawer close.
  useEffect(() => {
    if (wasMobileOpen.current && !mobileOpen && !isDesktop) {
      menuButtonRef.current?.focus();
    }
    wasMobileOpen.current = mobileOpen;
  }, [mobileOpen, isDesktop]);

  // Lock body scroll while the mobile drawer is open.
  useEffect(() => {
    if (!mobileOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = previous;
    };
  }, [mobileOpen]);

  return (
    <div className="min-h-full bg-canvas">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:text-small focus:shadow-md"
      >
        Skip to content
      </a>

      <Sidebar
        collapsed={collapsed}
        onToggleCollapsed={() => setCollapsed((value) => !value)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        inactive={!isDesktop && !mobileOpen}
      />

      <div
        className={cn(
          'flex min-h-full flex-col transition-[padding] duration-[180ms] ease-standard',
          collapsed ? 'lg:pl-[68px]' : 'lg:pl-[240px]',
        )}
      >
        <Topbar
          onOpenMobileNav={() => setMobileOpen(true)}
          mobileNavOpen={mobileOpen}
          menuButtonRef={menuButtonRef}
        />
        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 px-4 py-5 md:px-5 lg:px-6 xl:px-8"
        >
          <div className="mx-auto w-full max-w-[1320px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
