"use client";
import { ArrowLeftRight, Bookmark, FileDown, ShoppingCart } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Picture } from "@/components/shop/bits";
import { useAction, useShop } from "@/components/shop/provider";
import { Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { Overlay } from "@/components/ui/overlay";
import { api, download } from "@/lib/api";
import { cn, inr, plural } from "@/lib/format";
import type { Card, MissingPart, Part } from "@/lib/types";
import { PartList } from "./parts";

/** A parts list the shopper can trim, swap, save, print and buy. */
export function PartsPicker({ title, required, optional, missing = [], inputs }: { title: string; required: Part[]; optional: Part[]; missing?: MissingPart[]; inputs?: Record<string, unknown> }) {
  const { addMany, me } = useShop(), { busy, run } = useAction();
  const [parts, setParts] = useState({ required, optional }), [off, setOff] = useState(new Set(optional.map((p) => p.variant_id))), [swap, setSwap] = useState<Part | null>(null), [name, setName] = useState<string | null>(null);
  const all = [...parts.required, ...parts.optional], on = all.filter((p) => !off.has(p.variant_id)), total = on.reduce((n, p) => n + Number(p.unit_price) * p.qty, 0), ready = on.filter((p) => p.in_stock), lines = on.map((p) => ({ variant_id: p.variant_id, qty: p.qty }));
  const toggle = (id: number) => setOff((s) => { const n = new Set(s); if (!n.delete(id)) n.add(id); return n; });
  const replace = (c: Card) => { const f = (p: Part): Part => (p.variant_id === swap!.variant_id ? { ...p, variant_id: c.variant_id, sku: c.sku, name: c.name, slug: c.slug, reason: `In place of ${p.name}. Check the wiring, because pins can differ.`, unit_price: c.price, line_total: String(Number(c.price) * p.qty), stock: c.stock, in_stock: c.in_stock, art: c.art, image: c.image } : p); setParts((x) => ({ required: x.required.map(f), optional: x.optional.map(f) })); setSwap(null); toast.success("Part replaced"); };
  const row = (p: Part) => <div className="flex shrink-0 items-center gap-1"><button type="button" onClick={() => setSwap(p)} aria-label={`Replace ${p.name}`} title="Replace" className="grid size-10 place-items-center rounded-full text-muted hover:bg-tile hover:text-link"><ArrowLeftRight className="size-4.5" /></button><label className="grid size-10 cursor-pointer place-items-center"><input type="checkbox" checked={!off.has(p.variant_id)} onChange={() => toggle(p.variant_id)} className="size-5 accent-[var(--brand)]" /><span className="sr-only">Include {p.name}</span></label></div>;
  return (
    <section aria-label="Parts list">
      {parts.required.length > 0 && <><h2 className="text-xl">Parts you need</h2><PartList items={parts.required} right={row} off={off} /></>}
      {parts.optional.length > 0 && <><h2 className="mt-8 text-xl">Nice to have</h2><PartList items={parts.optional} right={row} off={off} /></>}
      {missing.length > 0 && <Elsewhere title={title} items={missing} first={!all.length} />}
      {all.length > 0 && <div className="sticky bottom-16 z-20 mt-6 rounded-lg border bg-bg p-4 shadow-lift lg:bottom-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-4"><div className="flex-1"><p className="text-sm text-muted">{plural(on.length, "part")} selected</p><p className="num text-2xl font-bold">{inr(total)}</p></div><Button size="lg" busy={busy} disabled={!ready.length} onClick={() => run(() => addMany(ready.map((p) => ({ variant_id: p.variant_id, qty: Math.min(p.qty, p.stock) }))))} className="w-full sm:w-auto"><ShoppingCart className="size-5" aria-hidden />{ready.length < on.length ? `Add ${plural(ready.length, "available part")}` : "Add to cart"}</Button></div>
        <div className="mt-3 flex flex-wrap gap-x-6 border-t pt-2"><button type="button" className="link inline-flex min-h-10 items-center gap-2" disabled={!on.length || busy} onClick={() => run(() => download("/ai/bom.pdf", "bill-of-materials.pdf", { method: "POST", body: { title: title.slice(0, 160), items: lines, also: missing.filter((x) => !x.is_optional).map(({ name, qty }) => ({ name, qty })) } }))}><FileDown className="size-4" aria-hidden />Parts list PDF</button>{me ? <button type="button" className="link inline-flex min-h-10 items-center gap-2" disabled={!on.length} onClick={() => setName(title)}><Bookmark className="size-4" aria-hidden />Save project</button> : <Link href="/login?next=/project-builder" className="link inline-flex min-h-10 items-center gap-2"><Bookmark className="size-4" aria-hidden />Sign in to save</Link>}</div>
      </div>}
      <Overlay open={!!swap} onOpenChange={() => setSwap(null)} title="Replace this part" description={swap?.name} side="right">{swap && <Swaps id={swap.variant_id} pick={replace} />}</Overlay>
      <Overlay open={name !== null} onOpenChange={() => setName(null)} title="Save this project"><form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); if (await run(() => api("POST", "/ai/saved-projects", { body: { name, items: lines, inputs: inputs ?? {} } }))) { setName(null); toast.success("Saved to your account"); } }}><Input label="Name" required minLength={2} maxLength={120} value={name ?? ""} onChange={(e) => setName(e.target.value)} /><Button type="submit" block busy={busy}>Save</Button></form></Overlay>
    </section>
  );
}
/** Parts the build needs that the store does not sell yet, so nobody orders half a robot by mistake. */
function Elsewhere({ title, items, first }: { title: string; items: MissingPart[]; first: boolean }) {
  const need = items.filter((x) => !x.is_optional), note = `For ${title}: ${need.map((x) => `${x.qty} × ${x.name}`).join(", ")}`;
  return (
    <div className={cn("rounded-lg border bg-surface p-4 sm:p-5", !first && "mt-8")}>
      <h2 className="text-xl">{first ? "Parts you need" : "Also needed"}</h2><p className="mt-1 text-[length:var(--body)] text-muted">{first ? "We don’t sell these parts online yet." : "We don’t sell these online yet, so they are not in the total below."}</p>
      <ul className="mt-3 divide-y">{items.map((x) => <li key={x.name} className="flex gap-3 py-2.5"><span className="num w-9 shrink-0 text-muted">{x.qty} ×</span><span className="min-w-0"><span className="font-medium">{x.name}</span>{x.is_optional && <span className="text-sm text-muted"> (nice to have)</span>}{x.reason && <span className="block text-sm text-muted">{x.reason}</span>}</span></li>)}</ul>
      {need.length > 0 && <Button asChild variant={first ? "primary" : "outline"} className="mt-4"><Link href={`/request-quote?kind=custom_kit&note=${encodeURIComponent(note.slice(0, 900))}`}>Ask us to source these</Link></Button>}
    </div>
  );
}
function Swaps({ id, pick }: { id: number; pick: (c: Card) => void }) {
  const [list, setList] = useState<Card[] | null>(null), { run } = useAction(), [asked, setAsked] = useState(0);
  if (asked !== id) { setAsked(id); void run(() => api<Card[]>("GET", `/ai/replacements/${id}`)).then((r) => setList(r ?? [])); }
  if (!list) return <div className="space-y-3">{[1, 2, 3].map((x) => <Skeleton key={x} className="h-20" />)}</div>;
  if (!list.length) return <p className="text-muted">We don&rsquo;t stock a direct replacement for this part.</p>;
  return <><p className="mb-4 text-[length:var(--body)] text-muted">These parts have the same role. Compare voltage and pins before you swap.</p><ul className="divide-y">{list.map((c) => <li key={c.id} className="flex items-center gap-3 py-3"><Picture image={c.image} alt="" art={c.art} className="size-14 shrink-0" sizes="56px" /><div className="min-w-0 flex-1"><Link href={`/products/${c.slug}`} target="_blank" className="font-semibold hover:text-link">{c.name}</Link><p className={cn("num text-sm", !c.in_stock && "text-warn")}>{inr(c.price)}{!c.in_stock && ", out of stock"}</p></div><Button size="sm" variant="soft" onClick={() => pick(c)}>Use</Button></li>)}</ul></>;
}
