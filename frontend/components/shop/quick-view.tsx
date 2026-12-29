"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Notice, Skeleton } from "@/components/ui/bits";
import { Overlay } from "@/components/ui/overlay";
import { api, message } from "@/lib/api";
import type { Card, Product } from "@/lib/types";
import { Picture } from "./bits";
import { BuyBox } from "./buy-box";

export function QuickView({ slug, card, open, onOpenChange }: { slug: string; card: Card; open: boolean; onOpenChange: (v: boolean) => void }) {
  const [p, setP] = useState<Product | null>(null), [error, setError] = useState("");
  useEffect(() => { const c = new AbortController(); api<Product>("GET", `/products/${slug}`, { signal: c.signal }).then(setP).catch((e) => { if (e.name !== "AbortError") setError(message(e)); }); return () => c.abort(); }, [slug]);
  return (
    <Overlay open={open} onOpenChange={onOpenChange} title={card.name} hideTitle className="sm:w-[min(94vw,54rem)]">
      <div data-fly-root className="grid gap-6 pt-5 sm:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <Picture image={card.image} alt={card.image_alt} art={card.art} className="mx-auto aspect-square w-2/3 sm:w-full" />
        <div className="min-w-0">
          <h2 className="pr-10 text-2xl">{card.name}</h2>
          <p className="mb-5 mt-2 text-muted">{card.short_description}</p>
          {error ? <Notice tone="bad">{error}</Notice> : p ? <BuyBox p={p} compact onAdded={() => onOpenChange(false)} /> : <><Skeleton className="h-9 w-32" /><Skeleton className="mt-5 h-11" /><Skeleton className="mt-3 h-11" /></>}
          <Link href={`/products/${slug}`} className="link mt-5 inline-block">See full details</Link>
        </div>
      </div>
    </Overlay>
  );
}
