import "server-only";
import { get } from "./server";
import type { Listing } from "./types";

export type Search = Promise<Record<string, string | string[] | undefined>>;
const ALLOWED = /^(q|category|brand|tag|collection|kind|min_price|max_price|in_stock|min_rating|offer|voltage|current|origin|sort|page|spec_[a-z0-9_]{1,40})$/;

/** Turns page address filters into an API query. Unknown names are dropped, so junk in a link cannot break the page. */
export async function listing(searchParams: Search, fixed: Record<string, string> = {}): Promise<Listing> {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(await searchParams)) if (ALLOWED.test(k) && !(k in fixed)) for (const x of [v].flat()) if (x && valid(k, x)) p.append(k, x.slice(0, 200));
  for (const [k, v] of Object.entries(fixed)) if (!(k === "sort" && p.has("sort"))) p.set(k, v);
  p.sort();
  return get<Listing>(`/products?${p}`, 15);
}
function valid(k: string, v: string) {
  if (k === "min_price" || k === "max_price") return /^\d{1,7}(\.\d{1,2})?$/.test(v);
  if (k === "page") return /^[1-9]\d{0,3}$/.test(v);
  if (k === "min_rating") return /^[1-5]$/.test(v);
  if (k === "in_stock" || k === "offer") return /^(true|false)$/.test(v);
  if (k === "sort") return /^(relevance|popularity|newest|price_asc|price_desc|rating)$/.test(v);
  if (k === "kind") return /^(simple|kit)$/.test(v);
  return true;
}
