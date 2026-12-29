"use client";
import { ArrowLeftRight, Plus } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { Badge, Notice } from "@/components/ui/bits";
import { cn, inr, pct } from "@/lib/format";
import type { KitItem, KitOption, Product } from "@/lib/types";
import { Picture, Qty } from "./bits";
import { BuyBox, type KitConfig } from "./buy-box";

type Row = { item: KitItem; pick: KitOption; qty: number };

/** Swap parts, change quantities and add extras. Kit stock is always the stock of its scarcest part. */
export function KitBuilder({ p, children }: { p: Product; children: React.ReactNode }) {
  const kit = p.kit!, [rows, setRows] = useState<Row[]>(() => kit.items.map((i) => ({ item: i, pick: i, qty: i.is_optional ? 0 : i.qty }))), [open, setOpen] = useState<number | null>(null);
  const set = (n: number, change: Partial<Row>) => setRows((r) => r.map((x, i) => (i === n ? { ...x, ...change } : x)));
  const state = useMemo<KitConfig>(() => {
    const live = rows.filter((r) => r.qty > 0), sum = live.reduce((a, r) => a + Number(r.pick.price) * r.qty, 0);
    return { config: live.map((r) => ({ variant_id: r.pick.variant_id, qty: r.qty })), price: Math.round(sum * (100 - Number(kit.discount_pct))) / 100, regular: sum, stock: live.length ? Math.min(...live.map((r) => Math.floor(r.pick.stock / r.qty))) : 0 };
  }, [rows, kit.discount_pct]);
  const changed = rows.some((r) => r.pick.variant_id !== r.item.variant_id || r.qty !== (r.item.is_optional ? 0 : r.item.qty));
  const line = (r: Row, n: number) => (
    <li key={r.item.variant_id} className={cn("py-4 transition-opacity", r.qty === 0 && "opacity-75")}>
      <div className="flex items-center gap-4">
        <Picture image={r.pick.image} alt="" art={r.pick.art} className="size-16 shrink-0" sizes="64px" />
        <div className="min-w-0 flex-1">
          <Link href={`/products/${r.pick.slug}`} className="font-semibold hover:text-link">{r.pick.name}</Link>
          {r.item.note && <p className="text-sm text-muted">{r.item.note}</p>}
          <p className="num text-sm text-muted">{inr(r.pick.price)} each{r.pick.stock <= 0 && <Badge tone="bad" className="ml-2">Out of stock</Badge>}</p>
        </div>
        {r.item.is_optional && r.qty === 0 ? <button type="button" disabled={r.pick.stock <= 0} onClick={() => set(n, { qty: 1 })} className="inline-flex h-10 items-center gap-1.5 rounded-full bg-tile px-4 font-semibold transition hover:bg-brand hover:text-white active:scale-95 disabled:opacity-40"><Plus className="size-4" aria-hidden />Add<span className="sr-only"> {r.pick.name}</span></button>
          : <Qty small value={r.qty} min={r.item.is_optional ? 0 : r.item.qty} max={r.item.max_qty} onChange={(qty) => set(n, { qty })} label={r.pick.name} />}
      </div>
      {r.item.alternatives.length > 0 && (
        <div className="mt-2 pl-20">
          <button type="button" aria-expanded={open === n} onClick={() => setOpen(open === n ? null : n)} className="link inline-flex min-h-6 items-center gap-1.5 text-sm"><ArrowLeftRight className="size-4" aria-hidden />Swap this part</button>
          {open === n && <ul className="mt-2 grid gap-2 sm:grid-cols-2">{[r.item, ...r.item.alternatives].map((a) => { const on = a.variant_id === r.pick.variant_id, diff = Number(a.price) - Number(r.pick.price); return <li key={a.variant_id}><button type="button" aria-pressed={on} disabled={a.stock <= 0} onClick={() => { set(n, { pick: a }); setOpen(null); }} className={cn("flex w-full items-center gap-3 rounded-md border p-2 text-left transition disabled:opacity-40", on ? "border-brand bg-tile" : "border-line hover:border-ink")}><Picture image={a.image} alt="" art={a.art} className="size-11 shrink-0" sizes="44px" /><span className="min-w-0"><span className="line-clamp-2 text-sm font-semibold">{a.name}</span><span className="num text-sm text-muted">{on ? "In your kit" : diff === 0 ? "Same price" : diff > 0 ? `${inr(diff)} more` : `${inr(-diff)} less`}</span></span></button></li>; })}</ul>}
        </div>
      )}
    </li>
  );
  return (
    <>
      <div className="lg:col-start-2 lg:row-start-1">{children}<BuyBox p={p} kit={state} /></div>
      <section className="lg:col-span-2" aria-labelledby="kit-parts">
        <h2 id="kit-parts" className="text-2xl">What is in this kit</h2>
        <p className="mt-2 text-muted">Swap a part, change a quantity or add an extra. {Number(kit.discount_pct) > 0 && `Buying it as a kit takes ${pct(kit.discount_pct)}% off the parts.`} The cart confirms the final price.</p>
        <div className="mt-4 grid gap-x-14 lg:grid-cols-2">
          <div><h3 className="border-b pb-3 text-lg">Included</h3><ul className="divide-y">{rows.map((r, n) => (r.item.is_optional ? null : line(r, n)))}</ul></div>
          {rows.some((r) => r.item.is_optional) && <div><h3 className="border-b pb-3 text-lg">Optional extras</h3><ul className="divide-y">{rows.map((r, n) => (r.item.is_optional ? line(r, n) : null))}</ul></div>}
        </div>
        {changed && <Notice className="mt-5">Your kit is now {inr(state.price)}. <button type="button" className="link" onClick={() => setRows(kit.items.map((i) => ({ item: i, pick: i, qty: i.is_optional ? 0 : i.qty })))}>Put it back to the standard kit</button></Notice>}
      </section>
    </>
  );
}
