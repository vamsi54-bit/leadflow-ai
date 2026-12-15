import { useEffect, useRef, useState, type DependencyList } from 'react';

export type AsyncState<T> = {
  data: T | null;
  error: unknown;
  loading: boolean;
};

/**
 * Minimal server-state hook: load, keep the last value while refreshing, and
 * expose a retry. There is no global cache; every mutation calls `refresh` on
 * the resources it affected, which is predictable at this scale.
 */
export function useAsync<T>(
  load: () => Promise<T>,
  deps: DependencyList,
  options: { enabled?: boolean } = {},
) {
  const enabled = options.enabled ?? true;
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<AsyncState<T>>({ data: null, error: null, loading: enabled });
  const loadRef = useRef(load);
  loadRef.current = load;

  useEffect(() => {
    if (!enabled) {
      setState({ data: null, error: null, loading: false });
      return;
    }
    let active = true;
    setState((previous) => ({ ...previous, loading: true, error: null }));

    loadRef
      .current()
      .then((data) => {
        if (active) setState({ data, error: null, loading: false });
      })
      .catch((error: unknown) => {
        if (active) setState({ data: null, error, loading: false });
      });

    return () => {
      active = false;
    };
    // The caller supplies the meaningful dependencies; `version` drives retry.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version, enabled]);

  return {
    ...state,
    refresh: () => setVersion((value) => value + 1),
  };
}
