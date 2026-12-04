/* JSON data loading for the static site: each page fetches the envelopes
 * exported by pipeline/export_site_data.py from /data/<name>.json. */

import { useEffect, useState } from "react";
import type { Envelope } from "./types";

const cache = new Map<string, Promise<Envelope<unknown>>>();

export function fetchEnvelope<T>(name: string): Promise<Envelope<T>> {
  const existing = cache.get(name);
  if (!existing) {
    const pending = fetch(`/data/${name}.json`)
      .then((response) => {
        if (!response.ok) {
          console.error(`site data fetch failed: /data/${name}.json -> HTTP ${response.status}`);
          return { data: null } as Envelope<T>;
        }
        return response.json() as Promise<Envelope<T>>;
      })
      .catch((error) => {
        // Surface fetch/parse failures loudly: a silently swallowed error
        // renders as "no data cached" and is indistinguishable from a real
        // empty state.
        console.error(`site data fetch/parse failed: /data/${name}.json`, error);
        return { data: null } as Envelope<T>;
      });
    cache.set(name, pending as Promise<Envelope<unknown>>);
    return pending;
  }
  return existing as Promise<Envelope<T>>;
}

export interface DataState<T> {
  envelope: Envelope<T> | null;
  loading: boolean;
}

export function useData<T>(name: string): DataState<T> {
  const [state, setState] = useState<DataState<T>>({
    envelope: null,
    loading: true,
  });

  useEffect(() => {
    let cancelled = false;
    fetchEnvelope<T>(name).then((envelope) => {
      if (!cancelled) {
        setState({ envelope, loading: false });
      }
    });
    return () => {
      cancelled = true;
    };
  }, [name]);

  return state;
}

/** Envelope helper mirroring utils.cache.get_cache_metadata. */
export function envelopeData<T>(envelope: Envelope<T> | null): T | null {
  return envelope?.data ?? null;
}
