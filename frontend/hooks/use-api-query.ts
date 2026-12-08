"use client";

import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

interface QueryState<T> {
  data: T | null;
  error: Error | null;
  loading: boolean;
  refetch: () => void;
}

interface QueryResult<T> {
  path: string | null;
  data: T | null;
  error: Error | null;
}

export function useApiQuery<T>(path: string | null, refreshMs?: number): QueryState<T> {
  const [result, setResult] = useState<QueryResult<T>>({ path: null, data: null, error: null });
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    if (!path) return;

    let active = true;
    const load = async () => {
      try {
        const result = await apiGet<T>(path);
        if (!active) return;
        setResult({ path, data: result, error: null });
      } catch (queryError) {
        if (!active) return;
        setResult({
          path,
          data: null,
          error: queryError instanceof Error ? queryError : new Error("未知错误"),
        });
      }
    };

    void load();
    const interval = refreshMs ? window.setInterval(() => void load(), refreshMs) : undefined;
    return () => {
      active = false;
      if (interval !== undefined) window.clearInterval(interval);
    };
  }, [path, refreshMs, revision]);

  return {
    data: result.path === path ? result.data : null,
    error: result.path === path ? result.error : null,
    loading: path !== null && result.path !== path,
    refetch: () => setRevision((value) => value + 1),
  };
}
