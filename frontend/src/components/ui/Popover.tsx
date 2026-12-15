import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { cn } from '@/utils/cn';
import { Button } from './Button';

/**
 * A non-modal panel anchored to a trigger. Unlike Dialog it does not lock scroll
 * or trap focus, but Escape and click-outside close it and focus returns to the
 * trigger. Use it for filters and compact settings, never for destructive
 * confirmation.
 */
export function Popover({
  label,
  triggerLabel,
  triggerIcon,
  align = 'start',
  children,
  className,
}: {
  label: string;
  triggerLabel: string;
  triggerIcon?: ReactNode;
  align?: 'start' | 'end';
  children: ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const panelId = useId();

  useEffect(() => {
    if (!open) return;

    const closeWithFocus = () => {
      setOpen(false);
      triggerRef.current?.focus();
    };

    const handlePointerDown = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeWithFocus();
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    panelRef.current?.focus();

    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={rootRef} className="relative inline-flex">
      <Button
        ref={triggerRef}
        variant="secondary"
        size="sm"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={() => setOpen((value) => !value)}
        className={open ? 'border-accent-300 bg-accent-50 text-accent-700' : undefined}
      >
        {triggerIcon}
        {triggerLabel}
      </Button>

      {open ? (
        <div
          ref={panelRef}
          id={panelId}
          role="dialog"
          aria-label={label}
          tabIndex={-1}
          className={cn(
            'absolute top-full z-40 mt-1 w-72 rounded-md border border-border bg-surface p-3 shadow-md outline-none',
            align === 'end' ? 'right-0' : 'left-0',
            className,
          )}
        >
          {children}
        </div>
      ) : null}
    </div>
  );
}
