import { useId, useState, type ReactNode } from 'react';
import { cn } from '@/utils/cn';

export function Tooltip({
  content,
  children,
  side = 'top',
  className,
}: {
  content: string;
  children: ReactNode;
  side?: 'top' | 'bottom' | 'right';
  className?: string;
}) {
  const id = useId();
  const [visible, setVisible] = useState(false);

  const position =
    side === 'bottom'
      ? 'top-full mt-1.5 left-1/2 -translate-x-1/2'
      : side === 'right'
        ? 'left-full ml-2 top-1/2 -translate-y-1/2'
        : 'bottom-full mb-1.5 left-1/2 -translate-x-1/2';

  return (
    <span className={cn('relative inline-flex', className)}>
      <span
        aria-describedby={visible ? id : undefined}
        onMouseEnter={() => setVisible(true)}
        onMouseLeave={() => setVisible(false)}
        onFocus={() => setVisible(true)}
        onBlur={() => setVisible(false)}
        className="inline-flex"
      >
        {children}
      </span>
      {visible ? (
        <span
          id={id}
          role="tooltip"
          className={cn(
            'pointer-events-none absolute z-50 max-w-56 rounded-sm bg-sidebar px-2 py-1 text-caption text-sidebar-ink shadow-md',
            position,
          )}
        >
          {content}
        </span>
      ) : null}
    </span>
  );
}
