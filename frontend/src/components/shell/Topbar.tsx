import {
  LayoutGrid,
  LogOut,
  Menu,
  Search,
  Settings,
  UserRound,
} from 'lucide-react';
import { useEffect, useState, type FormEvent, type Ref } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { pageTitle } from '@/config/navigation';
import { useAuth } from '@/auth/auth-context';
import { DropdownMenu } from '@/components/ui/DropdownMenu';
import { initials } from '@/utils/format';

export function Topbar({
  onOpenMobileNav,
  mobileNavOpen,
  menuButtonRef,
}: {
  onOpenMobileNav: () => void;
  mobileNavOpen: boolean;
  menuButtonRef: Ref<HTMLButtonElement>;
}) {
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [query, setQuery] = useState('');

  // Keep the field aligned with the list when the URL carries a search term.
  useEffect(() => {
    if (pathname === '/app/leads') {
      setQuery(new URLSearchParams(search).get('q') ?? '');
    }
  }, [pathname, search]);

  const submitSearch = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = query.trim();
    navigate(trimmed ? `/app/leads?q=${encodeURIComponent(trimmed)}` : '/app/leads');
  };

  const signOut = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-b border-border bg-canvas px-4 md:gap-3 md:px-5 lg:px-6 xl:px-8">
      <button
        ref={menuButtonRef}
        type="button"
        onClick={onOpenMobileNav}
        aria-label="Open navigation"
        aria-expanded={mobileNavOpen}
        aria-controls="app-sidebar"
        className="-ml-1 inline-flex size-9 shrink-0 items-center justify-center rounded-md text-ink-secondary hover:bg-surface-sunken hover:text-ink lg:hidden"
      >
        <Menu className="size-5" strokeWidth={1.75} aria-hidden />
      </button>

      <div className="min-w-0">
        <nav
          aria-label="Breadcrumb"
          className="hidden items-center gap-1.5 text-caption text-ink-tertiary sm:flex"
        >
          <span>LeadFlow AI</span>
          <span aria-hidden>/</span>
          <span className="truncate text-ink-secondary">{pageTitle(pathname)}</span>
          {user?.organization.is_demo ? (
            <span className="ml-1 rounded-full border border-border bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium tracking-wide text-ink-tertiary">
              Demo workspace
            </span>
          ) : null}
        </nav>
        <h1 className="truncate text-h3 text-ink sm:hidden">{pageTitle(pathname)}</h1>
      </div>

      <form
        onSubmit={submitSearch}
        role="search"
        className="ml-auto hidden min-w-0 items-center sm:flex"
      >
        <label htmlFor="topbar-search" className="sr-only">
          Search leads
        </label>
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-ink-tertiary"
            strokeWidth={1.75}
            aria-hidden
          />
          <input
            id="topbar-search"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search leads"
            className="h-8 w-40 rounded-md border border-border-strong bg-surface pr-2.5 pl-8 text-small text-ink shadow-xs placeholder:text-ink-tertiary focus:w-56 focus:border-accent-500 md:w-48 md:focus:w-64"
          />
        </div>
      </form>

      <Link
        to="/app/leads"
        aria-label="Search leads"
        className="ml-auto inline-flex size-8 shrink-0 items-center justify-center rounded-md text-ink-secondary transition-colors hover:bg-surface-sunken hover:text-ink sm:hidden"
      >
        <Search className="size-4" strokeWidth={1.75} aria-hidden />
      </Link>

      <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
        {import.meta.env.DEV ? (
          <Link
            to="/app/dev/components"
            className="hidden h-8 items-center gap-1.5 rounded-md px-2.5 text-small text-ink-secondary transition-colors hover:bg-surface-sunken hover:text-ink md:inline-flex"
          >
            <LayoutGrid className="size-4" strokeWidth={1.75} aria-hidden />
            Design system
          </Link>
        ) : null}

        <div className="hidden min-w-0 text-right lg:block">
          <p className="truncate text-caption font-medium text-ink">{user?.name}</p>
          <p className="truncate text-caption text-ink-tertiary">
            {user?.organization.display_name}
          </p>
        </div>

        <DropdownMenu
          label={user ? `${initials(user.name)} account menu` : 'Account menu'}
          items={[
            {
              label: 'Workspace settings',
              icon: <Settings />,
              onSelect: () => navigate('/app/settings'),
            },
            ...(import.meta.env.DEV
              ? [
                  {
                    label: 'Design system',
                    icon: <LayoutGrid />,
                    onSelect: () => navigate('/app/dev/components'),
                  },
                ]
              : []),
            { type: 'separator' as const },
            {
              label: 'Sign out',
              icon: <LogOut />,
              destructive: true,
              onSelect: () => void signOut(),
            },
          ]}
          trigger={
            <span className="inline-flex items-center gap-2">
              <span className="flex size-8 items-center justify-center rounded-full border border-border-strong bg-surface text-[11px] font-medium text-ink-secondary">
                {user ? (
                  initials(user.name)
                ) : (
                  <UserRound className="size-4" strokeWidth={1.75} aria-hidden />
                )}
              </span>
            </span>
          }
        />
      </div>
    </header>
  );
}
