import { CircleAlert, CircleCheck, Info, X } from 'lucide-react';
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { cn } from '@/utils/cn';
import {
  ToastContext,
  type ToastInput,
  type ToastItem,
  type ToastTone,
} from './toast-context';

const toneStyles: Record<ToastTone, { icon: ReactNode; shell: string }> = {
  success: {
    icon: <CircleCheck className="size-5 text-success-600" strokeWidth={1.75} aria-hidden />,
    shell: 'border-success-100',
  },
  error: {
    icon: <CircleAlert className="size-5 text-danger-600" strokeWidth={1.75} aria-hidden />,
    shell: 'border-danger-100',
  },
  info: {
    icon: <Info className="size-5 text-accent-600" strokeWidth={1.75} aria-hidden />,
    shell: 'border-border',
  },
};

let nextId = 1;
const MAX_VISIBLE = 3;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const timers = useRef<Map<number, number>>(new Map());

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((item) => item.id !== id));
    const timer = timers.current.get(id);
    if (timer) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
  }, []);

  const toast = useCallback(
    ({ tone = 'info', title, description }: ToastInput) => {
      const id = nextId++;
      setToasts((current) => [...current, { id, tone, title, description }].slice(-MAX_VISIBLE));
      // Errors stay until dismissed: they usually require action.
      if (tone !== 'error') {
        const timer = window.setTimeout(() => dismiss(id), 5000);
        timers.current.set(id, timer);
      }
    },
    [dismiss],
  );

  useEffect(() => {
    const current = timers.current;
    return () => {
      current.forEach((timer) => window.clearTimeout(timer));
      current.clear();
    };
  }, []);

  const value = useMemo(() => ({ toast }), [toast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        aria-atomic="false"
        className="pointer-events-none fixed inset-x-4 top-4 z-[60] flex flex-col items-center gap-2 sm:inset-x-auto sm:right-6 sm:bottom-6 sm:top-auto sm:items-end"
      >
        {toasts.map((item) => (
          <div
            key={item.id}
            role={item.tone === 'error' ? 'alert' : 'status'}
            className={cn(
              'pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border bg-surface px-4 py-3 shadow-md',
              toneStyles[item.tone].shell,
            )}
          >
            {toneStyles[item.tone].icon}
            <div className="min-w-0 flex-1">
              <p className="text-small font-medium text-ink">{item.title}</p>
              {item.description ? (
                <p className="mt-0.5 text-caption text-ink-tertiary">{item.description}</p>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className="-mr-1 -mt-0.5 inline-flex size-6 shrink-0 items-center justify-center rounded-sm text-ink-tertiary hover:bg-surface-sunken hover:text-ink"
            >
              <X className="size-3.5" strokeWidth={2} aria-hidden />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
