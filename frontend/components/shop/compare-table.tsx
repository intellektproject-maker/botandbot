"use client";
import { X } from "lucide-react";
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
  const { compare, toggleCompare, add } = useShop(), [data, setData] = useState<{ key: string; products: Row[]; spec_labels: string[] } | null>(null), [ready, setReady] = useState(false), key = compare.join(",");
  useEffect(() => { const id = setTimeout(() => setReady(true), 150); return () => clearTimeout(id); }, []);
  useEffect(() => { if (key) api<{ products: Row[]; spec_labels: string[] }>("GET", `/products/compare?ids=${key}`).then((r) => setData({ ...r, key })).catch(() => {}); }, [key]);
  if (!key) return ready ? <Empty title="Nothing to compare yet" art={<ProductArt name="ultrasonic" />} action={<Button asChild><Link href="/products">Browse products</Link></Button>}>Choose Compare on any product page to add it here.</Empty> : <Skeleton className="h-64" />;
  if (!data) return <Skeleton className="h-96" />;
  const ps = data.products.filter((p) => compare.includes(p.id));
  const rows: [string, (p: Row) => string][] = [["Availability", (p) => (p.in_stock ? "In stock" : "Out of stock")], ["Brand", (p) => p.brand ?? ""], ["Voltage", (p) => p.voltage], ["Current", (p) => p.current], ["Power", (p) => p.power_rating], ...data.spec_labels.map((l): [string, (p: Row) => string] => [l, (p) => p.specs[l] ?? ""]), ["Size", (p) => p.dimensions], ["Weight", (p) => p.weight], ["Warranty", (p) => p.warranty]];
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison table">
      <table className="w-full min-w-[640px] table-fixed border-collapse">
        <thead><tr><td className="w-40" />{ps.map((p) => (
          <th key={p.id} scope="col" className="px-3 pb-5 text-left align-top font-normal"><div data-fly-root className="relative"><Picture image={p.image} alt="" art={p.art} className="aspect-square max-w-48" /><button type="button" onClick={() => toggleCompare(p.id)} aria-label={`Remove ${p.name}`} className="absolute left-2 top-2 grid size-9 place-items-center rounded-full bg-bg"><X className="size-4" /></button><Link href={`/products/${p.slug}`} className="mt-3 block font-semibold hover:text-link">{p.name}</Link><Price price={p.price} regular={p.regular_price} /><Button size="sm" className="mt-3" disabled={!p.in_stock} onClick={(e) => add({ variant_id: p.variant_id, qty: p.min_qty, name: p.name, from: e.currentTarget })}>Add to cart</Button></div></th>))}</tr></thead>
        <tbody>{rows.map(([label, f]) => { const v = ps.map(f); if (v.every((x) => !x)) return null; const differ = new Set(v).size > 1; return <tr key={label} className={cn("border-t", differ && ps.length > 1 && "bg-tile")}><th scope="row" className="px-3 py-3 text-left text-sm font-semibold">{label}</th>{v.map((x, i) => <td key={ps[i].id} className="px-3 py-3 align-top">{x || <span className="text-muted">Not listed</span>}</td>)}</tr>; })}</tbody>
      </table>
    </div>
  );
}
