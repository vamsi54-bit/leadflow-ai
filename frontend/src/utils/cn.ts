import { clsx, type ClassValue } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

/**
 * tailwind-merge does not know our semantic type scale, so `text-body` would be
 * treated as a text colour and silently remove `text-white`. Registering every
 * size in the font-size group keeps colour and size independent in `cn`.
 */
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      'font-size': [
        { text: ['display', 'h1', 'h2', 'h3', 'body', 'small', 'label', 'caption', 'metric'] },
      ],
    },
  },
});

/**
 * Merge conditional class names and resolve conflicting Tailwind utilities.
 * Every component uses this so callers can override styles predictably.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
