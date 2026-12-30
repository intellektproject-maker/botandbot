import "server-only";
import { notFound } from "next/navigation";
import { cache } from "react";
import type { Store } from "./types";

const API = (process.env.API_URL || "http://localhost:8000").replace(/\/$/, "") + "/api/v1";
export const SITE = (process.env.SITE_URL || "http://localhost:3000").replace(/\/$/, "");

/** Public catalogue data for server rendering. Cached briefly, so a price change shows within seconds and traffic spikes stay cheap. */
export async function get<T>(path: string, revalidate = 20): Promise<T> {
  const res = await fetch(API + path, { ...(revalidate ? { next: { revalidate } } : { cache: "no-store" as const }), signal: AbortSignal.timeout(20_000) });
  if (res.status === 404) notFound();
  if (!res.ok) throw new Error(`API answered ${res.status} for ${path.split("?")[0]}`);
  return res.json() as Promise<T>;
}

// The empty artwork covers a page that was cached just before an update of the API.
export const getStore = cache(async () => { const s = await get<Store>("/store", 20); return s.artwork ? s : { ...s, artwork: { pictures: {} } }; });
