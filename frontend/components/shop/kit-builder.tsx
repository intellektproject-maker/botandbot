"use client";
import { ArrowLeftRight, Check, CircleAlert, CircleCheck, CircleHelp, Plus, RotateCcw, ShoppingCart } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Badge, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { AnimatePresence, m } from "@/components/ui/motion";
import { Rupees } from "@/components/ui/number";
import { api } from "@/lib/api";
import { cn, inr, pct, plural } from "@/lib/format";
import type { Check as Verdict, KitItem, KitOption, Product } from "@/lib/types";
import { Picture, Qty } from "./bits";
import { BuyBox, type KitConfig } from "./buy-box";
import { useShop } from "./provider";

type Row = { item: KitItem; pick: KitOption; qty: number };
const TONE = { ok: [CircleCheck, "text-ok"], warn: [CircleAlert, "text-warn"], unknown: [CircleHelp, "text-muted"] } as const;

/** Swap parts, change quantities and add extras. Kit stock is always the stock of its scarcest part. */
export function KitBuilder({ p, children, after }: { p: Product; children: React.ReactNode; after?: React.ReactNode }) {
  const kit = p.kit!, fresh = () => kit.items.map((i): Row => ({ item: i, pick: i, qty: i.is_optional ? 0 : i.qty })), [rows, setRows] = useState<Row[]>(fresh), [open, setOpen] = useState<number | null>(null);
  const set = (n: number, change: Partial<Row>) => setRows((r) => r.map((x, i) => (i === n ? { ...x, ...change } : x)));
  const state = useMemo<KitConfig>(() => {
    const live = rows.filter((r) => r.qty > 0), sum = live.reduce((a, r) => a + Number(r.pick.price) * r.qty, 0);
    return { config: live.map((r) => ({ variant_id: r.pick.variant_id, qty: r.qty })), price: Math.round(sum * (100 - Number(kit.discount_pct))) / 100, regular: sum, stock: live.length ? Math.min(...live.map((r) => Math.floor(r.pick.stock / r.qty))) : 0 };
  }, [rows, kit.discount_pct]);
  const changed = rows.some((r) => r.pick.variant_id !== r.item.variant_id || r.qty !== (r.item.is_optional ? 0 : r.item.qty));
  const line = (r: Row, n: number) => {
    const extra = r.item.is_optional, off = extra && r.qty === 0;
    return (
      <li key={r.item.variant_id} className={cn("panel p-3 transition-colors sm:p-4", !off && extra && "border-brand/60", open === n && "border-ink/30")}>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
          <Picture image={r.pick.image} alt="" art={r.pick.art} className="size-16 shrink-0 rounded-md" sizes="64px" />
          <div className="min-w-0 flex-1">
            <Link href={`/products/${r.pick.slug}`} className="font-medium leading-snug hover:text-link">{r.pick.name}</Link>
            <p className="text-sm text-muted">{r.item.note}{r.item.note && ", "}<span className="num">{inr(r.pick.price)} each</span>{r.pick.stock <= 0 && <Badge tone="bad" className="ml-2">Out of stock</Badge>}</p>
          </div>
          <div className="flex items-center gap-2 max-sm:w-full max-sm:justify-end">
            {r.item.alternatives.length > 0 && <Button variant="outline" size="sm" aria-expanded={open === n} onClick={() => setOpen(open === n ? null : n)}><ArrowLeftRight className="size-4" aria-hidden />Swap<span className="sr-only"> {r.pick.name}</span></Button>}
            {off ? <Button variant="outline" size="sm" disabled={r.pick.stock <= 0} onClick={() => set(n, { qty: 1 })}><Plus className="size-4" aria-hidden />Add<span className="sr-only"> {r.pick.name}</span></Button>
              : <Qty small value={r.qty} min={extra ? 0 : r.item.qty} max={r.item.max_qty} onChange={(qty) => set(n, { qty })} label={r.pick.name} />}
          </div>
        </div>
        <AnimatePresence initial={false}>
          {open === n && (
            <m.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
              <ul className="grid gap-2 pt-4 sm:grid-cols-2">
                {[r.item, ...r.item.alternatives].map((a) => {
                  const on = a.variant_id === r.pick.variant_id, diff = Number(a.price) - Number(r.pick.price);
                  return (
                    <li key={a.variant_id}><button type="button" aria-pressed={on} disabled={a.stock <= 0} onClick={() => { set(n, { pick: a }); setOpen(null); }} className={cn("flex w-full items-center gap-3 rounded-md border p-2 text-left transition disabled:opacity-40", on ? "border-brand bg-tile" : "border-line hover:border-ink")}>
                      <Picture image={a.image} alt="" art={a.art} className="size-11 shrink-0" sizes="44px" /><span className="min-w-0 flex-1"><span className="line-clamp-2 text-sm font-medium">{a.name}</span><span className="num text-sm text-muted">{a.stock <= 0 ? "Out of stock" : on ? "In your kit" : diff === 0 ? "Same price" : `${diff > 0 ? "+" : "−"}${inr(Math.abs(diff))}`}</span></span>{on && <Check className="size-4.5 shrink-0 text-link" aria-hidden />}
                    </button></li>
                  );
                })}
              </ul>
            </m.div>
          )}
        </AnimatePresence>
      </li>
    );
  };
  const required = rows.flatMap((r, n) => (r.item.is_optional ? [] : [line(r, n)])), extras = rows.flatMap((r, n) => (r.item.is_optional ? [line(r, n)] : []));
  return (
    <>
      <div className="lg:col-start-2 lg:row-start-1">{children}<BuyBox p={p} kit={state} />{after}</div>
      <section className="pt-4 lg:col-span-2" aria-labelledby="kit-parts" id="kit">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-8 lg:grid-cols-[minmax(0,1fr)_380px] lg:gap-10">
          <div>
            <h2 id="kit-parts" className="text-2xl">Make this kit yours</h2>
            <p className="mt-2 max-w-2xl text-muted">{kit.items.some((x) => x.alternatives.length) ? "Swap a part, change a quantity" : "Change a quantity"}{kit.items.some((x) => x.is_optional) && " or add an extra"}. {Number(kit.discount_pct) > 0 && `Buying it as a kit takes ${pct(kit.discount_pct)}% off the parts.`}</p>
            <h3 className="mb-3 mt-6 text-lg">Included</h3><ul className="space-y-2.5">{required}</ul>
            {extras.length > 0 && <><h3 className="mb-3 mt-8 text-lg">Optional extras</h3><ul className="space-y-2.5">{extras}</ul></>}
          </div>
          <Summary p={p} rows={rows} state={state} reset={changed ? () => setRows(fresh()) : undefined} />
        </div>
      </section>
    </>
  );
}

/** What the shopper has chosen so far: every part, the saving, and whether the parts work together. */
function Summary({ p, rows, state, reset }: { p: Product; rows: Row[]; state: KitConfig; reset?: () => void }) {
  const { add, t } = useShop(), [busy, setBusy] = useState(false), [checks, setChecks] = useState<{ key: string; list: Verdict[] } | null>(null), live = rows.filter((r) => r.qty > 0), ids = live.map((r) => r.pick.variant_id).join(",");
  useEffect(() => {
    const c = new AbortController(), id = setTimeout(() => api<Verdict[]>("POST", "/ai/compatibility", { body: { items: ids.split(",").map((x) => ({ variant_id: Number(x), qty: 1 })) }, signal: c.signal }).then((list) => setChecks({ key: ids, list })).catch(() => {}), 200);
    return () => { clearTimeout(id); c.abort(); };
  }, [ids]);
  const list = checks?.list ?? [], worst = list.some((x) => x.level === "warn") ? "warn" : list.some((x) => x.level === "unknown") ? "unknown" : "ok", [Icon, tone] = TONE[worst], notes = list.filter((x) => x.level !== "ok"), saved = state.regular - state.price;
  return (
    <aside aria-label="Your kit" className="panel lg:sticky lg:top-36">
      <div className="border-b p-5">
        <div className="flex items-baseline justify-between gap-3"><h3 className="text-lg">Your kit</h3><span className="num text-sm text-muted">{plural(live.length, "part")}</span></div>
        <ul className="mt-3 flex flex-wrap gap-1.5"><AnimatePresence initial={false} mode="popLayout">{live.map((r) => <m.li key={r.pick.variant_id} layout initial={{ opacity: 0, scale: 0.7 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.7 }} className="relative" title={r.pick.name}><Picture image={r.pick.image} alt={r.pick.name} art={r.pick.art} className="size-13 rounded-md" sizes="52px" />{r.qty > 1 && <span className="num absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-ink px-1 text-[11px] font-bold text-bg">{r.qty}</span>}</m.li>)}</AnimatePresence></ul>
      </div>
      <div className="border-b p-5" aria-live="polite">
        {!checks ? <><Skeleton className="h-5 w-2/3" /><Skeleton className="mt-2 h-4 w-full" /></> : list.length === 0 ? <p className="text-sm text-muted">There is nothing to check between these parts.</p> : (
          <details className={cn("group transition-opacity", checks.key !== ids && "opacity-50")} open={worst === "warn" || undefined}>
            <summary className="flex list-none items-center gap-2.5 font-medium [&::-webkit-details-marker]:hidden"><Icon className={cn("size-5 shrink-0", tone)} aria-hidden /><span className="flex-1">{worst === "ok" ? "These parts work together" : worst === "warn" ? `${plural(notes.length, "point")} to look at` : "Some ratings are not known"}</span><span className="text-sm font-normal text-link group-open:hidden">Details</span></summary>
            <ul className="mt-3 space-y-2.5 text-sm">{list.map((x, i) => { const [I, c] = TONE[x.level]; return <li key={i} className="flex gap-2.5"><I className={cn("mt-0.5 size-4 shrink-0", c)} aria-label={x.level === "ok" ? "Passed" : x.level === "warn" ? "Needs attention" : "Not known"} /><span><b className="font-medium">{x.title}.</b> <span className="text-muted">{x.detail}</span></span></li>; })}</ul>
          </details>
        )}
      </div>
      <div data-fly-root className="p-5">
        <dl className="space-y-1.5 text-[length:var(--body)]"><div className="flex justify-between"><dt className="text-muted">Parts bought one by one</dt><dd className="num">{inr(state.regular)}</dd></div>{saved > 0 && <div className="flex justify-between text-ok"><dt>Kit saving</dt><dd className="num">−{inr(saved)}</dd></div>}<div className="flex items-baseline justify-between pt-2"><dt className="font-semibold">Kit price</dt><dd className="text-2xl font-bold"><Rupees value={state.price} /></dd></div></dl>
        <Button block size="lg" className="mt-4" busy={busy} disabled={state.stock < 1} onClick={async (e) => { const from = e.currentTarget; setBusy(true); await add({ variant_id: p.variant_id, qty: 1, kit_config: state.config, name: p.name, from }); setBusy(false); }}><ShoppingCart className="size-5" aria-hidden />{state.stock < 1 ? t("outOfStock") : t("add")}</Button>
        {reset && <button type="button" onClick={reset} className="mt-3 inline-flex min-h-9 w-full items-center justify-center gap-2 text-sm font-medium text-muted hover:text-ink"><RotateCcw className="size-4" aria-hidden />Back to the standard kit</button>}
        <p className="mt-2 text-center text-sm text-muted">The cart confirms the final price.</p>
      </div>
    </aside>
  );
}
