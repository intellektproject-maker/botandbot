"use client";
import { ChevronDown, LayoutGrid, LoaderCircle, Rows3, Search, SlidersHorizontal, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Slider } from "radix-ui";
import { useEffect, useState, useTransition } from "react";
import { Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { AnimatePresence, m } from "@/components/ui/motion";
import { Overlay } from "@/components/ui/overlay";
import { cn, inr, plural } from "@/lib/format";
import type { Listing } from "@/lib/types";
import { Grid, ProductCard, ProductRow } from "./product-card";
import { Robot } from "@/components/shop/robot";

const SORTS = [["relevance", "Best match"], ["popularity", "Most bought"], ["newest", "Newest"], ["price_asc", "Price, low to high"], ["price_desc", "Price, high to low"], ["rating", "Best rated"], ["origin", "Country of origin"]];

/** Filters live in the address, so a filtered page can be shared, bookmarked and reopened with Back. */
export function ListingView({ data, fixed = [], emptyText }: { data: Listing; fixed?: string[]; emptyText?: string }) {
  const params = useSearchParams(), path = usePathname(), router = useRouter(), [pending, start] = useTransition(), [open, setOpen] = useState(false), [rows, setRows] = useState(false);
  useEffect(() => { try { setRows(localStorage.getItem("listing") === "rows"); } catch { /* not available */ } }, []); // eslint-disable-line react-hooks/set-state-in-effect
  const view = (on: boolean) => { setRows(on); try { localStorage.setItem("listing", on ? "rows" : "grid"); } catch { /* not available */ } };
  const push = (change: (p: URLSearchParams) => void) => { const p = new URLSearchParams(params.toString()); change(p); p.delete("page"); start(() => router.push(`${path}${p.size ? `?${p}` : ""}`, { scroll: false })); };
  const toggle = (k: string, v: string) => push((p) => { const all = p.getAll(k), has = all.includes(v); p.delete(k); (has ? all.filter((x) => x !== v) : [...all, v]).forEach((x) => p.append(k, x)); });
  const single = (k: string, v: string | null) => push((p) => { if (v && p.get(k) !== v) p.set(k, v); else p.delete(k); });
  const { facets: f } = data, active: { label: string; off: () => void }[] = [];
  for (const [k, v] of params.entries()) {
    if (["q", "sort", "page", ...fixed].includes(k)) continue;
    const spec = k.startsWith("spec_") ? f.specs.find((s) => s.key === k.slice(5)) : undefined;
    const label = k === "brand" ? f.brands.find((b) => b.slug === v)?.name ?? v : k === "category" ? f.categories.find((c) => c.slug === v)?.name ?? v : k === "min_price" ? `Above ${inr(v)}` : k === "max_price" ? `Below ${inr(v)}` : k === "origin" ? `Made in ${v}` : k === "in_stock" ? "In stock" : k === "offer" ? "On offer" : k === "min_rating" ? `${v} stars and up` : spec ? `${spec.label}: ${v}${spec.unit ? ` ${spec.unit}` : ""}` : v;
    active.push({ label, off: () => (k === "brand" || k === "origin" || k.startsWith("spec_") ? toggle(k, v) : single(k, null)) });
  }

  const box = (name: string, on: boolean, act: () => void, count?: number) => (
    <li key={name}><label className="flex min-h-9 cursor-pointer items-center gap-3 rounded-sm hover:text-link"><input type="checkbox" checked={on} onChange={act} className="size-4.5 accent-[var(--brand)]" /><span className="flex-1">{name}</span>{count !== undefined && <span className="num text-sm text-muted">{count}</span>}</label></li>
  );
  const group = (title: string, children: React.ReactNode, isOpen = true) => <details key={title} open={isOpen} className="group border-b py-1 last:border-0"><summary className="flex min-h-11 list-none items-center justify-between font-semibold [&::-webkit-details-marker]:hidden">{title}<ChevronDown className="size-4 text-muted transition group-open:rotate-180" aria-hidden /></summary><div className="pb-4">{children}</div></details>;
  const filters = (
    <div>
      {group("Availability", <ul>{box("In stock", params.get("in_stock") === "true", () => single("in_stock", "true"))}{!fixed.includes("offer") && box("On offer", params.get("offer") === "true", () => single("offer", "true"))}</ul>)}
      {group("Price", <PriceFilter key={`${params.get("min_price")}-${params.get("max_price")}`} min={f.price.min} max={f.price.max} from={params.get("min_price") ?? ""} to={params.get("max_price") ?? ""} apply={(a, b) => push((p) => { if (a) p.set("min_price", a); else p.delete("min_price"); if (b) p.set("max_price", b); else p.delete("max_price"); })} />)}
      {!fixed.includes("category") && f.categories.length > 1 && group("Category", <Options items={f.categories.map((c) => ({ name: c.name, node: box(c.name, params.get("category") === c.slug, () => single("category", c.slug), c.count) }))} />)}
      {!fixed.includes("brand") && f.brands.length > 1 && group("Brand", <Options items={f.brands.map((b) => ({ name: b.name, node: box(b.name, params.getAll("brand").includes(b.slug), () => toggle("brand", b.slug), b.count) }))} />)}
      {f.origins.length > 0 && group("Country of origin", <Options items={f.origins.map((o) => ({ name: o.value, node: box(o.value, params.getAll("origin").includes(o.value), () => toggle("origin", o.value), o.count) }))} />, params.has("origin"))}
      {f.voltage.length > 1 && group("Voltage", <Options items={f.voltage.map((v) => ({ name: v.value, node: box(v.value, params.get("voltage") === v.value, () => single("voltage", v.value), v.count) }))} />)}
      {f.current.length > 1 && group("Current", <ul className="max-h-56 overflow-y-auto">{f.current.map((v) => box(v.value, params.get("current") === v.value, () => single("current", v.value), v.count))}</ul>, false)}
      {f.specs.filter((s) => s.values.length > 1).slice(0, 8).map((s) => group(s.label, <ul className="max-h-56 overflow-y-auto">{s.values.map((v) => box(`${v.value}${s.unit ? ` ${s.unit}` : ""}`, params.getAll(`spec_${s.key}`).includes(v.value), () => toggle(`spec_${s.key}`, v.value), v.count))}</ul>, params.has(`spec_${s.key}`)))}
      {group("Rating", <ul>{[4, 3].map((n) => box(`${n} stars and up`, params.get("min_rating") === String(n), () => single("min_rating", String(n))))}</ul>, params.has("min_rating"))}
    </div>
  );
  const clear = () => push((p) => { [...p.keys()].forEach((k) => { if (k !== "q" && k !== "sort" && !fixed.includes(k)) p.delete(k); }); });
  const link = (n: number) => { const p = new URLSearchParams(params.toString()); if (n > 1) p.set("page", String(n)); else p.delete("page"); return `${path}${p.size ? `?${p}` : ""}`; };
  if (!data.total && !active.length) return <Empty title={params.get("q") ? "No products match" : "Nothing here yet"} art={<Robot pose="search" stand="ultrasonic" />} action={<><Button asChild><Link href="/products">See all products</Link></Button><Button asChild variant="outline"><Link href="/request-quote">Request a part</Link></Button></>}>{emptyText ?? "Try a more general word."}</Empty>; // nothing to filter or sort
  return (
    <div className="grid gap-8 lg:grid-cols-[248px_1fr]">
      <aside aria-label="Filters" className="panel hidden self-start px-4 pb-2 pt-1 lg:block">{filters}</aside>
      <div className="min-w-0">
        <div className="sticky top-[125px] z-20 -mx-4 flex items-center gap-3 bg-bg/95 px-4 py-3 backdrop-blur lg:static lg:mx-0 lg:px-0 lg:pt-0">
          <p className="num mr-auto flex items-center gap-2 text-muted" role="status">{plural(data.total, "product")}{pending && <LoaderCircle className="size-4 animate-spin" aria-label="Updating" />}</p>
          <Button variant="outline" size="sm" className="lg:hidden" onClick={() => setOpen(true)}><SlidersHorizontal className="size-4" aria-hidden />Filter{active.length > 0 && ` (${active.length})`}</Button>
          <div role="group" aria-label="Layout" className="hidden overflow-hidden rounded-md border sm:flex">{([[false, LayoutGrid, "Grid"], [true, Rows3, "List with specifications"]] as const).map(([v, Icon, name]) => <button key={name} type="button" aria-pressed={rows === v} aria-label={name} title={name} onClick={() => view(v)} className={cn("grid size-9 place-items-center transition", rows === v ? "bg-ink text-bg" : "text-muted hover:text-ink")}><Icon className="size-4.5" aria-hidden /></button>)}</div>
          <label className="flex items-center gap-2 text-sm"><span className="hidden text-muted sm:inline">Sort by</span><span className="sr-only sm:hidden">Sort by</span><select value={params.get("sort") ?? "relevance"} onChange={(e) => push((p) => { if (e.target.value === "relevance") p.delete("sort"); else p.set("sort", e.target.value); })} className="h-9 rounded-md border bg-bg px-2 text-sm font-semibold">{SORTS.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
        </div>
        <AnimatePresence initial={false}>
          {active.length > 0 && (
            <m.ul key="chips" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="flex flex-wrap gap-2 overflow-hidden" aria-label="Active filters">
              <AnimatePresence initial={false} mode="popLayout">
                {active.map((a) => <m.li key={a.label} layout initial={{ opacity: 0, scale: 0.85 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.85 }} className="pb-4"><button type="button" onClick={a.off} className="inline-flex min-h-9 items-center gap-2 rounded-md border bg-surface px-3 text-sm font-medium transition hover:border-ink">{a.label}<X className="size-3.5" aria-label="Remove" /></button></m.li>)}
                <m.li key="clear" layout className="pb-4"><button type="button" onClick={clear} className="link min-h-9 px-2 text-sm">Clear all</button></m.li>
              </AnimatePresence>
            </m.ul>
          )}
        </AnimatePresence>
        <h2 className="sr-only">Products</h2>
        <div className={cn("transition-opacity duration-200", pending && "opacity-45")} aria-busy={pending}>
          {data.items.length ? (rows ? <ul className="space-y-3">{data.items.map((p) => <li key={p.id}><ProductRow p={p} /></li>)}</ul> : <Grid className="lg:grid-cols-3 xl:grid-cols-4">{data.items.map((p, i) => <ProductCard key={p.id} p={p} priority={i < 4} />)}</Grid>)
            : <Empty title="No products match" art={<Robot pose="search" stand="ultrasonic" />} action={<>{active.length > 0 && <Button onClick={clear}>Clear filters</Button>}<Button asChild variant="outline"><Link href="/assistant">Ask the assistant</Link></Button><Button asChild variant="outline"><Link href="/request-quote">Request this part</Link></Button></>}>{emptyText ?? "Try fewer filters or a more general word."}</Empty>}
        </div>
        {data.pages > 1 && (
          <nav aria-label="Pages" className="mt-12 flex items-center justify-center gap-2">
            {data.page > 1 && <Button asChild variant="outline"><Link href={link(data.page - 1)} rel="prev">Previous</Link></Button>}
            <span className="num px-3 text-muted">Page {data.page} of {data.pages}</span>
            {data.page < data.pages && <Button asChild variant="outline"><Link href={link(data.page + 1)} rel="next">Next</Link></Button>}
          </nav>
        )}
      </div>
      <Overlay open={open} onOpenChange={setOpen} title="Filter" side="bottom">{filters}<div className="sticky -bottom-5 -mx-5 -mb-5 flex gap-3 border-t bg-bg p-4"><Button variant="outline" className="flex-1" onClick={clear}>Clear</Button><Button className="flex-1" onClick={() => setOpen(false)}>Show {data.total}</Button></div></Overlay>
    </div>
  );
}

/** A list of checkboxes, with a small search once it gets long. */
function Options({ items }: { items: { name: string; node: React.ReactNode }[] }) {
  const [q, setQ] = useState(""), found = items.filter((x) => x.name.toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <>
      {items.length > 7 && <label className="mb-2 flex h-9 items-center gap-2 rounded-md border px-2.5 text-muted focus-within:border-link"><Search className="size-4 shrink-0" aria-hidden /><span className="sr-only">Find in this list</span><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find" className="w-full bg-transparent text-sm text-ink outline-none placeholder:text-muted" /></label>}
      <ul className="max-h-60 overflow-y-auto">{found.map((x) => x.node)}</ul>{!found.length && <p className="text-sm text-muted">Nothing with that name.</p>}
    </>
  );
}

/** Drag either end or type an amount. The steps follow the size of the range. */
function PriceFilter({ min, max, from, to, apply }: { min: string; max: string; from: string; to: string; apply: (a: string, b: string) => void }) {
  const low = Math.floor(Number(min)), high = Math.max(low + 1, Math.ceil(Number(max))), [a, setA] = useState(from), [b, setB] = useState(to), cls = "num h-10 w-full rounded-md border bg-bg px-2.5";
  const x = Math.min(high, Math.max(low, a ? Number(a) : low)), y = Math.min(high, Math.max(x, b ? Number(b) : high)), thumb = "block size-5 rounded-full border-2 border-brand bg-bg shadow-card transition-transform hover:scale-110 active:scale-95";
  const send = (p: number, q: number) => apply(p <= low ? "" : String(p), q >= high ? "" : String(q));
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); apply(a, b); }} className="space-y-3">
      <Slider.Root min={low} max={high} step={Math.max(1, Math.round((high - low) / 200))} value={[x, y]} minStepsBetweenThumbs={1} onValueChange={([p, q]) => { setA(p <= low ? "" : String(p)); setB(q >= high ? "" : String(q)); }} onValueCommit={([p, q]) => send(p, q)} className="relative mx-2.5 flex h-8 touch-none select-none items-center">
        <Slider.Track className="relative h-1 grow rounded-full bg-line"><Slider.Range className="absolute h-full rounded-full bg-brand" /></Slider.Track><Slider.Thumb aria-label="Lowest price" className={thumb} /><Slider.Thumb aria-label="Highest price" className={thumb} />
      </Slider.Root>
      <div className="flex items-center gap-2"><input inputMode="numeric" aria-label="Lowest price in rupees" placeholder={String(low)} value={a} onChange={(e) => setA(e.target.value.replace(/\D/g, "").slice(0, 7))} className={cls} /><span aria-hidden className="text-muted">to</span><input inputMode="numeric" aria-label="Highest price in rupees" placeholder={String(high)} value={b} onChange={(e) => setB(e.target.value.replace(/\D/g, "").slice(0, 7))} className={cls} /></div>
      <Button type="submit" size="sm" variant="soft" block>Apply price</Button>
    </form>
  );
}
