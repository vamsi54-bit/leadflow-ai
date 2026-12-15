import {
  BarChart3,
  CalendarClock,
  LayoutDashboard,
  MessageSquareText,
  Settings,
  Users,
  Workflow,
  type LucideIcon,
} from 'lucide-react';

export type NavItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
};

/** Primary product navigation. Order matches the information hierarchy. */
export const primaryNavigation: NavItem[] = [
  { to: '/app', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/app/leads', label: 'Leads', icon: Users },
  { to: '/app/follow-ups', label: 'Follow-ups', icon: CalendarClock },
  { to: '/app/automation', label: 'Automation', icon: Workflow },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/app/ai', label: 'AI assistant', icon: MessageSquareText },
];

export const secondaryNavigation: NavItem[] = [
  { to: '/app/settings', label: 'Settings', icon: Settings },
];

/** Route titles used by the topbar. First match wins. */
const pageTitles: Array<{ match: RegExp; title: string }> = [
  { match: /^\/app\/leads\/[^/]+$/, title: 'Lead details' },
  { match: /^\/app\/leads$/, title: 'Leads' },
  { match: /^\/app\/follow-ups$/, title: 'Follow-ups' },
  { match: /^\/app\/automation$/, title: 'Automation' },
  { match: /^\/app\/analytics$/, title: 'Analytics' },
  { match: /^\/app\/ai$/, title: 'AI assistant' },
  { match: /^\/app\/settings$/, title: 'Settings' },
  { match: /^\/app\/dev\/components$/, title: 'Design system' },
  { match: /^\/app\/?$/, title: 'Dashboard' },
];

export function pageTitle(pathname: string): string {
  return pageTitles.find((entry) => entry.match.test(pathname))?.title ?? 'LeadFlow AI';
}
