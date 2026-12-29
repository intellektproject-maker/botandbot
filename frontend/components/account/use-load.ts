"use client";
import { useCallback, useEffect, useState } from "react";
import { api, message } from "@/lib/api";

/** Loads JSON from the API and exposes a reload. Requests that were overtaken are ignored. */
export function useLoad<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null), [error, setError] = useState(""), [n, setN] = useState(0), [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!path) return;
    const c = new AbortController();
    setLoading(true); // eslint-disable-line react-hooks/set-state-in-effect
    api<T>("GET", path, { signal: c.signal }).then((d) => { setData(d); setError(""); setLoading(false); }).catch((e) => { if (!c.signal.aborted) { setError(message(e)); setLoading(false); } });
    return () => c.abort();
  }, [path, n]);
  return { data, setData, error, loading, reload: useCallback(() => setN((x) => x + 1), []) };
}
