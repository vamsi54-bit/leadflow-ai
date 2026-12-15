import { createContext, useContext } from 'react';

export type ToastTone = 'success' | 'error' | 'info';

export type ToastItem = {
  id: number;
  tone: ToastTone;
  title: string;
  description?: string;
};

export type ToastInput = { tone?: ToastTone; title: string; description?: string };

export type ToastContextValue = { toast: (input: ToastInput) => void };

/**
 * Kept in its own module so `Toast.tsx` exports components only. A file that
 * exports both a hook and components cannot be fast-refreshed, and editing the
 * provider during development would otherwise drop the context for one render.
 */
export const ToastContext = createContext<ToastContextValue | null>(null);

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be used inside <ToastProvider>');
  return context;
}
