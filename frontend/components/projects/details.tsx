import { CircleAlert, CircleCheck, CircleHelp, ExternalLink } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/format";
import type { Check, Connection, Resource } from "@/lib/types";

/** Compatibility checks computed from the products' own voltage, current and interface data. */
export function Checks({ items }: { items: Check[] }) {
  const look = { ok: [CircleCheck, "text-ok"], warn: [CircleAlert, "text-warn"], unknown: [CircleHelp, "text-muted"] } as const;
  if (!items.length) return null;
  return <section><h2 className="mb-4 text-xl">Compatibility checks</h2><ul className="space-y-3">{items.map((c, i) => { const [Icon, tone] = look[c.level]; return <li key={i} className="flex gap-3 rounded-lg bg-surface p-4"><Icon className={cn("mt-0.5 size-5 shrink-0", tone)} aria-label={c.level === "ok" ? "Passed" : c.level === "warn" ? "Needs attention" : "Not known"} /><div><b>{c.title}</b><p className="text-[length:var(--body)] text-muted">{c.detail}</p>{c.sources.length > 0 && <p className="mt-1 text-sm">From: {c.sources.map((s, j) => <span key={s.slug}>{j > 0 && ", "}<Link href={`/products/${s.slug}`} className="link">{s.name}</Link></span>)}</p>}</div></li>; })}</ul></section>;
}
/** The wiring list, drawn like a wire between two terminals. */
export function Wiring({ items }: { items: Connection[] }) {
  if (!items.length) return null;
  return <section><h2 className="mb-1 text-xl">Wiring</h2><p className="mb-4 text-muted">Disconnect the battery before you change any wire.</p><ol className="space-y-2.5">{items.map((c, i) => <li key={i} className="rounded-lg border px-4 py-3"><div className="flex flex-wrap items-center gap-x-3 gap-y-1"><b className="font-mono text-[length:var(--body)]">{c.from}</b><span aria-hidden className="relative h-0.5 min-w-10 flex-1 rounded bg-brand before:absolute before:-left-0.5 before:-top-[3px] before:size-2 before:rounded-full before:bg-brand after:absolute after:-right-0.5 after:-top-[3px] after:size-2 after:rounded-full after:bg-brand" /><span className="sr-only">connects to</span><b className="font-mono text-[length:var(--body)]">{c.to}</b></div>{c.note && <p className="mt-1 text-sm text-muted">{c.note}</p>}</li>)}</ol></section>;
}
export function Resources({ items }: { items: Resource[] }) {
  if (!items.length) return null;
  return <section><h2 className="mb-3 text-xl">Learn more</h2><ul className="space-y-1">{items.map((r) => <li key={r.url}>{r.url.startsWith("/") ? <Link href={r.url} className="link inline-flex min-h-9 items-center">{r.title}</Link> : /^https:\/\//.test(r.url) ? <a href={r.url} target="_blank" rel="noreferrer" className="link inline-flex min-h-9 items-center gap-2">{r.title}<ExternalLink className="size-4" aria-hidden /></a> : r.title}</li>)}</ul></section>;
}
