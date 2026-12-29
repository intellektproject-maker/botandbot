import Link from "next/link";
import { Picture } from "@/components/shop/bits";
import { Badge } from "@/components/ui/bits";
import { cn, inr } from "@/lib/format";
import type { Part } from "@/lib/types";

export function PartList({ items, right, off }: { items: Part[]; right?: (p: Part) => React.ReactNode; off?: Set<number> }) {
  return (
    <ul className="divide-y">{items.map((p) => (
      <li key={p.variant_id} className="flex items-center gap-4 py-3">
        <Picture image={p.image} alt="" art={p.art} className={cn("size-16 shrink-0 transition-opacity", off?.has(p.variant_id) && "opacity-45")} sizes="64px" />
        <div className="min-w-0 flex-1"><Link href={`/products/${p.slug}`} className={cn("font-semibold hover:text-link", off?.has(p.variant_id) && "text-muted")}>{p.name}</Link>{p.reason && <p className="line-clamp-2 text-sm text-muted">{p.reason}</p>}<p className="num mt-0.5 text-sm"><span className="font-semibold">{p.qty} × {inr(p.unit_price)}</span>{!p.in_stock && <Badge tone="warn" className="ml-2">{p.stock ? `Only ${p.stock} in stock` : "Out of stock"}</Badge>}</p></div>
        {right ? right(p) : <b className="num">{inr(p.line_total)}</b>}
      </li>
    ))}</ul>
  );
}
