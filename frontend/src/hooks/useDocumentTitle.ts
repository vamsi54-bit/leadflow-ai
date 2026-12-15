import { useEffect } from 'react';

/** Keeps the document title in sync with the visible page. */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = title === 'LeadFlow AI' ? title : `${title} · LeadFlow AI`;
  }, [title]);
}
