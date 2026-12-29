/** Browser calls to the store API, through this site's own address. */
export class ApiFail extends Error {
  constructor(public status: number, public code: string, message: string, public details: unknown = null, public field?: string) { super(message); }
}

let csrf: string | null = null;
async function token(fresh = false) {
  if (!csrf || fresh) csrf = (await (await fetch("/api/v1/auth/csrf", { cache: "no-store" })).json()).token as string;
  return csrf;
}

export const resetCsrf = () => { csrf = null; };

type Options = { body?: unknown; form?: FormData; headers?: Record<string, string>; signal?: AbortSignal };

async function send(method: string, path: string, o: Options, retry = true): Promise<Response> {
  const headers: Record<string, string> = { ...o.headers };
  if (method !== "GET") headers["X-CSRF-Token"] = await token();
  if (o.body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`/api/v1${path}`, { method, headers, body: o.form ?? (o.body !== undefined ? JSON.stringify(o.body) : undefined), signal: o.signal, cache: "no-store" });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiFail(0, "offline", "We could not reach the store. Check your connection and try again.");
  }
  if (res.ok) return res;
  const err = (await res.json().catch(() => null))?.error;
  if (res.status === 403 && err?.code?.startsWith("csrf") && retry) { await token(true); return send(method, path, o, false); }
  const details = err?.details ?? null;
  const field = details && !Array.isArray(details) ? details.field : Array.isArray(details) ? details[0]?.field : undefined;
  throw new ApiFail(res.status, err?.code ?? "error", err?.message ?? "Something went wrong on our side. Please try again.", details, field);
}

export async function api<T>(method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE", path: string, o: Options = {}): Promise<T> {
  const res = await send(method, path, o);
  return res.status === 204 ? (undefined as T) : res.json();
}

/** Saves a file from the API (invoices, reports), including ones that need an order token header. */
export async function download(path: string, fallback: string, o: Options & { method?: "GET" | "POST" } = {}) {
  const res = await send(o.method ?? "GET", path, o);
  const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? fallback;
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Please try again.");
