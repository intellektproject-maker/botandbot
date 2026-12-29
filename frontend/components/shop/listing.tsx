"use client";
import { ChevronDown, LoaderCircle, SlidersHorizontal, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState, useTransition } from "react";
import { ProductArt } from "@/components/art";
import { Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Overlay } from "@/components/ui/overlay";
import { cn, inr, plural } from "@/lib/format";
import type { Listing } from "@/lib/types";
import { Grid, ProductCard } from "./product-card";

const SORTS = [["relevance", "Best match"], ["popularity", "Most bought"], ["newest", "Newest"], ["price_asc", "Price, low to high"], ["price_desc", "Price, high to low"], ["rating", "Best rated"]];

/** Filters live in the address, so a filtered page can be shared, bookmarked and reopened with Back. */
export function ListingView({ data, fixed = [], emptyText }: { data: Listing; fixed?: string[]; emptyText?: string }) {
  const params = useSearchParams(), path = usePathname(), router = useRouter(), [pending, start] = useTransition(), [open, setOpen] = useState(false);
  const push = (change: (p: URLSearchParams) => void) => { const p = new URLSearchParams(params.toString()); change(p); p.delete("page"); start(() => router.push(`${path}${p.size ? `?${p}` : ""}`, { scroll: false })); };
  const toggle = (k: string, v: string) => push((p) => { const all = p.getAll(k), has = all.includes(v); p.delete(k); (has ? all.filter((x) => x !== v) : [...all, v]).forEach((x) => p.append(k, x)); });
  const single = (k: string, v: string | null) => push((p) => { if (v && p.get(k) !== v) p.set(k, v); else p.delete(k); });
  const { facets: f } = data, active: { label: string; off: () => void }[] = [];
  for (const [k, v] of params.entries()) {
    if (["q", "sort", "page", ...fixed].includes(k)) continue;
    const spec = k.startsWith("spec_") ? f.specs.find((s) => s.key === k.slice(5)) : undefined;
    const label = k === "brand" ? f.brands.find((b) => b.slug === v)?.name ?? v : k === "category" ? f.categories.find((c) => c.slug === v)?.name ?? v : k === "min_price" ? `Above ${inr(v)}` : k === "max_price" ? `Below ${inr(v)}` : k === "in_stock" ? "In stock" : k === "offer" ? "On offer" : k === "min_rating" ? `${v} stars and up` : spec ? `${spec.label}: ${v}${spec.unit ? ` ${spec.unit}` : ""}` : v;
    active.push({ label, off: () => (k === "brand" || k.startsWith("spec_") ? toggle(k, v) : single(k, null)) });
  }

  const box = (name: string, on: boolean, act: () => void, count?: number) => (
    <li key={name}><label className="flex min-h-9 cursor-pointer items-center gap-3 rounded-sm hover:text-link"><input type="checkbox" checked={on} onChange={act} className="size-4.5 accent-[var(--brand)]" /><span className="flex-1">{name}</span>{count !== undefined && <span className="num text-sm text-muted">{count}</span>}</label></li>
  );
  const group = (title: string, children: React.ReactNode, isOpen = true) => <details key={title} open={isOpen} className="group border-b py-1 last:border-0"><summary className="flex min-h-11 list-none items-center justify-between font-semibold [&::-webkit-details-marker]:hidden">{title}<ChevronDown className="size-4 text-muted transition group-open:rotate-180" aria-hidden /></summary><div className="pb-4">{children}</div></details>;
  const filters = (
    <div>
      {group("Availability", <ul>{box("In stock", params.get("in_stock") === "true", () => single("in_stock", "true"))}{!fixed.includes("offer") && box("On offer", params.get("offer") === "true", () => single("offer", "true"))}</ul>)}
      {group("Price", <PriceFilter key={`${params.get("min_price")}-${params.get("max_price")}`} min={f.price.min} max={f.price.max} from={params.get("min_price") ?? ""} to={params.get("max_price") ?? ""} apply={(a, b) => push((p) => { if (a) p.set("min_price", a); else p.delete("min_price"); if (b) p.set("max_price", b); else p.delete("max_price"); })} />)}
      {!fixed.includes("category") && f.categories.length > 1 && group("Category", <ul className="max-h-64 overflow-y-auto">{f.categories.map((c) => box(c.name, params.get("category") === c.slug, () => single("category", c.slug), c.count))}</ul>)}
      {!fixed.includes("brand") && f.brands.length > 1 && group("Brand", <ul className="max-h-64 overflow-y-auto">{f.brands.map((b) => box(b.name, params.getAll("brand").includes(b.slug), () => toggle("brand", b.slug), b.count))}</ul>)}
      {f.voltage.length > 1 && group("Voltage", <ul className="max-h-56 overflow-y-auto">{f.voltage.map((v) => box(v.value, params.get("voltage") === v.value, () => single("voltage", v.value), v.count))}</ul>)}
      {f.current.length > 1 && group("Current", <ul className="max-h-56 overflow-y-auto">{f.current.map((v) => box(v.value, params.get("current") === v.value, () => single("current", v.value), v.count))}</ul>, false)}
      {f.specs.filter((s) => s.values.length > 1).slice(0, 8).map((s) => group(s.label, <ul className="max-h-56 overflow-y-auto">{s.values.map((v) => box(`${v.value}${s.unit ? ` ${s.unit}` : ""}`, params.getAll(`spec_${s.key}`).includes(v.value), () => toggle(`spec_${s.key}`, v.value), v.count))}</ul>, params.has(`spec_${s.key}`)))}
      {group("Rating", <ul>{[4, 3].map((n) => box(`${n} stars and up`, params.get("min_rating") === String(n), () => single("min_rating", String(n))))}</ul>, params.has("min_rating"))}
    </div>
  );
  const clear = () => push((p) => { [...p.keys()].forEach((k) => { if (k !== "q" && k !== "sort" && !fixed.includes(k)) p.delete(k); }); });
  const link = (n: number) => { const p = new URLSearchParams(params.toString()); if (n > 1) p.set("page", String(n)); else p.delete("page"); return `${path}${p.size ? `?${p}` : ""}`; };
  return (
    <div className="grid gap-8 lg:grid-cols-[248px_1fr]">
      <aside aria-label="Filters" className="panel hidden self-start px-4 pb-2 pt-1 lg:block">{filters}</aside>
      <div className="min-w-0">
        <div className="sticky top-[125px] z-20 -mx-4 flex items-center gap-3 bg-bg/95 px-4 py-3 backdrop-blur lg:static lg:mx-0 lg:px-0 lg:pt-0">
          <p className="num mr-auto flex items-center gap-2 text-muted" role="status">{plural(data.total, "product")}{pending && <LoaderCircle className="size-4 animate-spin" aria-label="Updating" />}</p>
          <Button variant="outline" size="sm" className="lg:hidden" onClick={() => setOpen(true)}><SlidersHorizontal className="size-4" aria-hidden />Filter{active.length > 0 && ` (${active.length})`}</Button>
          <label className="flex items-center gap-2 text-sm"><span className="hidden text-muted sm:inline">Sort by</span><span className="sr-only sm:hidden">Sort by</span><select value={params.get("sort") ?? "relevance"} onChange={(e) => push((p) => { if (e.target.value === "relevance") p.delete("sort"); else p.set("sort", e.target.value); })} className="h-9 rounded-md border bg-bg px-2 text-sm font-semibold">{SORTS.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
        </div>
        {active.length > 0 && <ul className="mb-4 flex flex-wrap gap-2" aria-label="Active filters">{active.map((a) => <li key={a.label}><button type="button" onClick={a.off} className="inline-flex min-h-8 items-center gap-1.5 rounded-full bg-tile px-3 text-sm font-semibold hover:bg-brand hover:text-white">{a.label}<X className="size-3.5" aria-label="Remove" /></button></li>)}<li><button type="button" onClick={clear} className="link min-h-8 px-2 text-sm">Clear all</button></li></ul>}
        <div className={cn("transition-opacity duration-200", pending && "opacity-45")}>
          {data.items.length ? <Grid className="lg:grid-cols-3 xl:grid-cols-4">{data.items.map((p, i) => <ProductCard key={p.id} p={p} priority={i < 4} />)}</Grid>
            : <Empty title="No products match" art={<ProductArt name="ultrasonic" />} action={<>{active.length > 0 && <Button onClick={clear}>Clear filters</Button>}<Button asChild variant="outline"><Link href="/assistant">Ask the assistant</Link></Button><Button asChild variant="outline"><Link href="/request-quote">Request this part</Link></Button></>}>{emptyText ?? "Try fewer filters or a more general word."}</Empty>}
        </div>
        {data.pages > 1 && (
          <nav aria-label="Pages" className="mt-12 flex items-center justify-center gap-2">
            {data.page > 1 && <Button asChild variant="outline"><Link href={link(data.page - 1)} rel="prev">Previous</Link></Button>}
            <span className="num px-3 text-muted">Page {data.page} of {data.pages}</span>
            {data.page < data.pages && <Button asChild variant="outline"><Link href={link(data.page + 1)} rel="next">Next</Link></Button>}
          </nav>
        )}
      </div>
      <Overlay open={open} onOpenChange={setOpen} title="Filter" side="bottom">{filters}<div className="sticky bottom-0 -mx-5 -mb-5 flex gap-3 border-t bg-bg p-4"><Button variant="outline" className="flex-1" onClick={clear}>Clear</Button><Button className="flex-1" onClick={() => setOpen(false)}>Show {data.total}</Button></div></Overlay>
    </div>
  );
}

function PriceFilter({ min, max, from, to, apply }: { min: string; max: string; from: string; to: string; apply: (a: string, b: string) => void }) {
  const [a, setA] = useState(from), [b, setB] = useState(to), cls = "num h-10 w-full rounded-md border bg-bg px-2.5";
  return (
    <form onSubmit={(e) => { e.preventDefault(); apply(a, b); }} className="space-y-2">
      <div className="flex items-center gap-2"><input inputMode="numeric" aria-label="Lowest price in rupees" placeholder={String(Math.floor(Number(min)))} value={a} onChange={(e) => setA(e.target.value.replace(/\D/g, ""))} className={cls} /><span aria-hidden className="text-muted">to</span><input inputMode="numeric" aria-label="Highest price in rupees" placeholder={String(Math.ceil(Number(max)))} value={b} onChange={(e) => setB(e.target.value.replace(/\D/g, ""))} className={cls} /></div>
      <Button type="submit" size="sm" variant="soft" block>Apply price</Button>
    </form>
  );
}
