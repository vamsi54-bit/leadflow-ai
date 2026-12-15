import { ArrowRight, Menu, X } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Brand } from '@/components/shell/Brand';
import { useAuth } from '@/auth/auth-context';
import { cn } from '@/utils/cn';

const anchors = [
  { href: '#product', label: 'Product' },
  { href: '#workflows', label: 'How it works' },
  { href: '#automation', label: 'Automation' },
  { href: '#analytics', label: 'Analytics' },
];

export function MarketingHeader() {
  const [open, setOpen] = useState(false);
  const { status } = useAuth();
  const location = useLocation();
  const signedIn = status === 'authenticated';

  if (location.pathname !== '/') return null;

  return (
    <header className="sticky top-0 z-30 border-b border-border/80 bg-canvas/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 w-full max-w-[1180px] items-center gap-6 px-4 sm:px-6 lg:px-8">
        <Brand />
        <nav aria-label="Landing page" className="hidden items-center gap-5 md:flex">
          {anchors.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-small text-ink-secondary transition-colors hover:text-ink"
            >
              {item.label}
            </a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <Link
            to={signedIn ? '/app' : '/login'}
            className="hidden h-9 items-center rounded-md px-3 text-small font-medium text-ink-secondary transition-colors hover:bg-surface-sunken hover:text-ink sm:inline-flex"
          >
            {signedIn ? 'Open workspace' : 'Sign in'}
          </Link>
          <Link
            to={signedIn ? '/app' : '/register'}
            className="inline-flex h-9 items-center gap-1.5 rounded-md bg-accent-500 px-3.5 text-small font-medium text-white shadow-xs transition-colors hover:bg-accent-600"
          >
            {signedIn ? 'Dashboard' : 'Start free'}
            <ArrowRight className="size-3.5" strokeWidth={2} aria-hidden />
          </Link>
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="landing-mobile-nav"
            aria-label={open ? 'Close menu' : 'Open menu'}
            className="-mr-1 inline-flex size-9 items-center justify-center rounded-md text-ink-secondary hover:bg-surface-sunken md:hidden"
          >
            {open ? (
              <X className="size-5" strokeWidth={1.75} aria-hidden />
            ) : (
              <Menu className="size-5" strokeWidth={1.75} aria-hidden />
            )}
          </button>
        </div>
      </div>

      {open ? (
        <nav
          id="landing-mobile-nav"
          aria-label="Landing page"
          className="border-t border-border bg-surface px-4 py-3 md:hidden"
        >
          <ul className="space-y-1">
            {anchors.map((item) => (
              <li key={item.href}>
                <a
                  href={item.href}
                  onClick={() => setOpen(false)}
                  className="flex h-10 items-center rounded-md px-2 text-body text-ink-secondary hover:bg-surface-subtle hover:text-ink"
                >
                  {item.label}
                </a>
              </li>
            ))}
            <li className="pt-1 sm:hidden">
              <Link
                to={signedIn ? '/app' : '/login'}
                className="flex h-10 items-center rounded-md px-2 text-body text-ink-secondary hover:bg-surface-subtle hover:text-ink"
              >
                {signedIn ? 'Open workspace' : 'Sign in'}
              </Link>
            </li>
          </ul>
        </nav>
      ) : null}
    </header>
  );
}

export function MarketingLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-full bg-canvas">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:text-small focus:shadow-md"
      >
        Skip to content
      </a>
      <MarketingHeader />
      <main id="main-content">{children}</main>
      <footer className="border-t border-border bg-surface-subtle">
        <div className="mx-auto flex w-full max-w-[1180px] flex-col gap-6 px-4 py-8 sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8">
          <div>
            <Brand />
            <p className="mt-2 max-w-sm text-small text-ink-tertiary">
              Lead management and follow-up automation for coaching institutes.
            </p>
          </div>
          <nav aria-label="Footer" className="flex flex-wrap gap-x-5 gap-y-2 text-small">
            <a href="#product" className="text-ink-secondary hover:text-ink">
              Product
            </a>
            <Link to="/login" className="text-ink-secondary hover:text-ink">
              Sign in
            </Link>
            <Link to="/register" className="text-ink-secondary hover:text-ink">
              Create workspace
            </Link>
          </nav>
        </div>
        <div className="border-t border-border">
          <div className="mx-auto w-full max-w-[1180px] px-4 py-4 text-caption text-ink-tertiary sm:px-6 lg:px-8">
            © {new Date().getFullYear()} LeadFlow AI. Your workspace data stays on your server.
          </div>
        </div>
      </footer>
    </div>
  );
}

export function MarketingSection({
  id,
  eyebrow,
  title,
  description,
  children,
  className,
}: {
  id?: string;
  eyebrow?: string;
  title: string;
  description?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section id={id} className={cn('scroll-mt-20 px-4 py-14 sm:px-6 sm:py-18 lg:px-8', className)}>
      <div className="mx-auto w-full max-w-[1180px]">
        <div className="max-w-2xl">
          {eyebrow ? (
            <p className="text-caption font-medium tracking-[0.12em] text-accent-600 uppercase">
              {eyebrow}
            </p>
          ) : null}
          <h2 className="mt-2 text-display text-ink">{title}</h2>
          {description ? (
            <p className="mt-3 text-body text-ink-secondary">{description}</p>
          ) : null}
        </div>
        <div className="mt-8">{children}</div>
      </div>
    </section>
  );
}
