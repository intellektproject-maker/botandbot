"use client";
import { ArrowLeft, ArrowRight } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { Card } from "@/lib/types";
import { ProductCard } from "./product-card";

/** A row of products that scrolls with touch, keyboard, trackpad or the arrows. */
export function Shelf({ title, sub, href, items }: { title: string; sub?: string; href?: string; items: Card[] }) {
  const row = useRef<HTMLUListElement>(null), [edge, setEdge] = useState({ start: true, end: false });
  const measure = () => { const r = row.current; if (r) setEdge({ start: r.scrollLeft < 8, end: r.scrollLeft + r.clientWidth > r.scrollWidth - 8 }); };
  useEffect(() => { measure(); addEventListener("resize", measure); return () => removeEventListener("resize", measure); }, []);
  if (!items.length) return null;
  const go = (d: number) => row.current?.scrollBy({ left: d * row.current.clientWidth * 0.85, behavior: "smooth" });
  const arrow = "hidden size-10 place-items-center rounded-md border border-line bg-bg transition hover:border-ink disabled:opacity-30 sm:grid";
  return (
    <section className="reveal py-8 sm:py-10">
      <div className="wrap">
        <div className="mb-5 flex items-end gap-4"><div className="min-w-0 flex-1"><h2 className="text-[22px] sm:text-[26px]">{title}</h2>{sub && <p className="mt-1.5 max-w-2xl text-muted">{sub}</p>}</div>{href && <Link href={href} className="link shrink-0 pb-1">View all</Link>}
          {!(edge.start && edge.end) && <div className="hidden gap-1.5 sm:flex"><button type="button" className={arrow} onClick={() => go(-1)} disabled={edge.start} aria-label={`Scroll ${title} back`}><ArrowLeft className="size-4.5" /></button><button type="button" className={arrow} onClick={() => go(1)} disabled={edge.end} aria-label={`Scroll ${title} forward`}><ArrowRight className="size-4.5" /></button></div>}
        </div>
        <ul ref={row} onScroll={measure} className="no-bar -mx-4 flex snap-x snap-mandatory gap-3 overflow-x-auto scroll-px-4 px-4 pb-6 sm:gap-4">
          {items.map((p) => <li key={p.id} className="w-[46vw] max-w-[256px] shrink-0 snap-start sm:w-[calc((min(100vw,1400px)-32px-64px)/5)] sm:min-w-[214px]"><ProductCard p={p} shelf={title} /></li>)}
        </ul>
      </div>
    </section>
  );
}
