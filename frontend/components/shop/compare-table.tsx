"use client";
import { Plus, Trophy, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ProductArt } from "@/components/art";
import { Empty, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cn } from "@/lib/format";
import type { Card } from "@/lib/types";
import { Picture, Price } from "./bits";
import { useShop } from "./provider";

type Row = Card & { power_rating: string; dimensions: string; weight: string; warranty: string; specs: Record<string, string> };

export function CompareTable() {
  const { compare, toggleCompare, add } = useShop(), [data, setData] = useState<{ key: string; products: Row[]; spec_labels: string[] } | null>(null), [ready, setReady] = useState(false), [only, setOnly] = useState(false), key = compare.join(",");
  useEffect(() => { const id = setTimeout(() => setReady(true), 150); return () => clearTimeout(id); }, []);
  useEffect(() => { if (key) api<{ products: Row[]; spec_labels: string[] }>("GET", `/products/compare?ids=${key}`).then((r) => setData({ ...r, key })).catch(() => {}); }, [key]);
  if (!key) return ready ? <Empty title="Nothing to compare yet" art={<span className="block size-36"><ProductArt name="ultrasonic" /></span>} action={<Button asChild><Link href="/products">Browse products</Link></Button>}>Choose Compare on any product to add it here.</Empty> : <Skeleton className="h-64" />;
  if (!data) return <Skeleton className="h-96" />;
  const ps = data.products.filter((p) => compare.includes(p.id)), many = ps.length > 1, cheapest = many ? Math.min(...ps.map((p) => Number(p.price))) : -1;
  const groups: [string, [string, (p: Row) => string][]][] = [
    ["Overview", [["Availability", (p) => (p.in_stock ? "In stock" : "Out of stock")], ["Brand", (p) => p.brand ?? ""], ["Rating", (p) => (p.rating_count ? `${Number(p.rating).toFixed(1)} from ${p.rating_count}` : "")], ["Warranty", (p) => p.warranty]]],
    ["Electrical", [["Voltage", (p) => p.voltage], ["Current", (p) => p.current], ["Power", (p) => p.power_rating]]],
    ["Specifications", data.spec_labels.map((l): [string, (p: Row) => string] => [l, (p) => p.specs[l] ?? ""])],
    ["Size and weight", [["Size", (p) => p.dimensions], ["Weight", (p) => p.weight]]],
  ];
  const shown = groups.map(([g, rows]) => [g, rows.map(([label, f]) => ({ label, v: ps.map(f) })).map((r) => ({ ...r, differ: new Set(r.v).size > 1 })).filter((r) => r.v.some(Boolean) && (!only || r.differ))] as const).filter(([, rows]) => rows.length);
  return (
    <>
      {many && <label className="mb-4 inline-flex cursor-pointer items-center gap-3 font-medium"><input type="checkbox" role="switch" checked={only} onChange={(e) => setOnly(e.target.checked)} className="peer sr-only" /><span aria-hidden className="relative h-6 w-11 rounded-full bg-line transition peer-checked:bg-brand peer-focus-visible:outline-3 peer-focus-visible:outline-link after:absolute after:left-0.5 after:top-0.5 after:size-5 after:rounded-full after:bg-white after:shadow-card after:transition peer-checked:after:translate-x-5" />Show only what differs</label>}
      <div className="panel overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison table">
        <table className="w-full table-fixed border-collapse" style={{ minWidth: `${130 + ps.length * 190}px` }}>
          <thead><tr>
            <td className="sticky left-0 z-10 w-[118px] border-r bg-bg p-3 align-bottom text-sm text-muted sm:w-48 sm:p-5">{ps.length} of 4 products</td>
            {ps.map((p) => (
              <th key={p.id} scope="col" className="border-r p-3 text-left align-top font-normal last:border-r-0 sm:p-5">
                <div data-fly-root className="flex h-full flex-col">
                  <div className="relative"><Link href={`/products/${p.slug}`} tabIndex={-1} aria-hidden><Picture image={p.image} alt="" art={p.art} className="aspect-[4/3] w-full rounded-md" sizes="260px" /></Link><button type="button" onClick={() => toggleCompare(p.id)} aria-label={`Remove ${p.name}`} className="absolute right-2 top-2 grid size-8 place-items-center rounded-md border bg-bg transition hover:border-ink"><X className="size-4" /></button>{Number(p.price) === cheapest && <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-sm bg-ok-bg px-2 py-0.5 text-xs font-semibold text-ok"><Trophy className="size-3" aria-hidden />Lowest price</span>}</div>
                  <Link href={`/products/${p.slug}`} className="mt-3 line-clamp-2 min-h-[2.9em] font-medium hover:text-link">{p.name}</Link><Price price={p.price} regular={p.regular_price} className="mt-1" />
                  {p.kind === "kit" ? <Button asChild size="sm" className="mt-3"><Link href={`/products/${p.slug}`}>Choose options</Link></Button> : <Button size="sm" className="mt-3" disabled={!p.in_stock} onClick={(e) => add({ variant_id: p.variant_id, qty: p.min_qty, name: p.name, from: e.currentTarget })}>Add to cart</Button>}
                </div>
              </th>
            ))}
            {ps.length < 4 && <td className="hidden w-44 p-5 align-middle lg:table-cell"><Link href="/products" className="flex aspect-square flex-col items-center justify-center gap-2 rounded-md border border-dashed text-center text-sm font-medium text-muted transition hover:border-ink hover:text-ink"><Plus className="size-6" aria-hidden />Add another</Link></td>}
          </tr></thead>
          {shown.map(([g, rows]) => (
            <tbody key={g}>
              <tr><th scope="colgroup" colSpan={ps.length + 1} className="border-y bg-surface px-3 py-2 text-left text-sm font-semibold sm:px-5">{g}</th>{ps.length < 4 && <td className="hidden border-y bg-surface lg:table-cell" />}</tr>
              {rows.map((r) => <tr key={r.label} className="border-b last:border-b-0"><th scope="row" className="sticky left-0 z-10 border-r bg-bg px-3 py-3 text-left text-sm font-normal text-muted sm:px-5">{r.label}</th>{r.v.map((x, i) => <td key={ps[i].id} className={cn("border-r px-3 py-3 align-top last:border-r-0 sm:px-5", many && r.differ && x && "font-semibold")}>{x || <span className="font-normal text-muted">Not listed</span>}</td>)}{ps.length < 4 && <td className="hidden lg:table-cell" />}</tr>)}
            </tbody>
          ))}
        </table>
      </div>
      {many && <p className="mt-3 text-sm text-muted">Values in bold differ between the products.</p>}
    </>
  );
}
