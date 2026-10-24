"use client";

import { useCallback, useEffect, useState } from "react";

// All calls go through our own Next.js proxy (same origin, API key added server-side).
export const API = "/api/proxy";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

/** Fetch JSON for `path`; exposes loading / error / reload. State is only set when the
 *  request settles (never synchronously inside the effect), as React recommends. */
export function useApi<T>(path: string | null) {
  const [version, setVersion] = useState(0);
  const [result, setResult] = useState<{ key: string; data: T | null; error: string | null } | null>(null);
  const key = `${path}#${version}`;

  useEffect(() => {
    if (path === null) return;
    let cancelled = false;
    apiFetch<T>(path).then(
      (data) => !cancelled && setResult({ key, data, error: null }),
      (e: unknown) => !cancelled && setResult({ key, data: null, error: e instanceof Error ? e.message : String(e) }),
    );
    return () => {
      cancelled = true;
    };
  }, [path, key]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const current = result?.key === key ? result : null;
  return {
    data: current?.data ?? null,
    error: current?.error ?? null,
    loading: path !== null && current === null,
    reload,
  };
}

export const pct = (x: number | null | undefined, digits = 1) =>
  x === null || x === undefined ? "—" : `${(x * 100).toFixed(digits)}%`;

export const num = (x: number | null | undefined, digits = 3) =>
  x === null || x === undefined ? "—" : x.toFixed(digits);

export const money = (x: number | null | undefined) => {
  if (x === null || x === undefined) return "—";
  const sign = x < 0 ? "-" : "";
  const v = Math.abs(x);
  if (v >= 1e6) return `${sign}£${(v / 1e6).toFixed(1)}m`;
  if (v >= 1e3) return `${sign}£${(v / 1e3).toFixed(0)}k`;
  return `${sign}£${v.toFixed(0)}`;
};
