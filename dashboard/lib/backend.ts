import "server-only";

import { clientIp } from "@/lib/session";

// Calls to the StockBook backend's /api routes. Only this server talks to the backend; the
// shared DASHBOARD_API_KEY proves it, and the visitor's IP is passed on for rate limits.

export type BackendResult<T> = { ok: boolean; status: number; data: T & { error?: string; message?: string } };

export async function backend<T = Record<string, unknown>>(
  path: string,
  init: { method?: string; body?: unknown; token?: string } = {},
): Promise<BackendResult<T>> {
  const base = process.env.BACKEND_URL?.replace(/\/$/, "");
  const key = process.env.DASHBOARD_API_KEY;
  if (!base || !key) {
    return { ok: false, status: 503, data: { message: "Sign-in isn't set up on this server yet." } as never };
  }
  const headers: Record<string, string> = {
    "X-Dashboard-Key": key,
    "X-Client-IP": await clientIp(),
  };
  if (init.body !== undefined) headers["Content-Type"] = "application/json";
  if (init.token) headers.Authorization = `Bearer ${init.token}`;
  try {
    const res = await fetch(`${base}/api${path}`, {
      method: init.method ?? (init.body !== undefined ? "POST" : "GET"),
      headers,
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
    });
    const data = await res.json().catch(() => ({}));
    if (typeof data.detail === "string" && !data.message) data.message = data.detail;
    return { ok: res.ok, status: res.status, data };
  } catch {
    return {
      ok: false, status: 503,
      data: { message: "StockBook can't be reached right now. Try again in a minute." } as never,
    };
  }
}

/** The link that opens the StockBook bot, or "" if the backend doesn't know it. */
export async function chatLink(): Promise<string> {
  const r = await backend<{ chat_link: string }>("/info");
  return r.ok ? r.data.chat_link ?? "" : "";
}
