"use client";
import { ArrowUp, MessageSquareText, ShoppingCart } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, buttonStyles } from "@/components/ui/button";
import { m } from "@/components/ui/motion";
import { cn } from "@/lib/format";
import type { Product } from "@/lib/types";
import { Picture, Price } from "./bits";
import { useShop } from "./provider";

/** Links to the parts of the page. The line follows what you are reading. */
export function SectionNav({ items }: { items: [id: string, name: string][] }) {
  const [here, setHere] = useState<string | undefined>(items[0]?.[0]);
  useEffect(() => {
    const seen = () => { let now: string | undefined = items[0]?.[0]; for (const [id] of items) { const el = document.getElementById(id); if (el && el.getBoundingClientRect().top < 220) now = id; } if (innerHeight + scrollY > document.body.scrollHeight - 40) now = items.at(-1)?.[0]; setHere(now); };
    let raf = 0; const on = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(seen); };
    seen(); addEventListener("scroll", on, { passive: true });
    return () => { cancelAnimationFrame(raf); removeEventListener("scroll", on); };
  }, [items]);
  return (
    <nav aria-label="On this page" className="no-bar sticky top-[125px] z-20 -mx-4 overflow-x-auto border-b bg-bg px-4 lg:top-[125px]"><ul className="flex gap-6 whitespace-nowrap">
      {items.map(([id, name]) => <li key={id}><a href={`#${id}`} aria-current={here === id ? "location" : undefined} className={cn("relative inline-flex h-12 items-center font-medium text-muted transition-colors hover:text-ink", here === id && "text-ink")}>{name}{here === id && <m.span layoutId="section-line" className="absolute inset-x-0 bottom-0 h-0.5 bg-brand dark:bg-link" transition={{ type: "spring", stiffness: 480, damping: 42 }} aria-hidden />}</a></li>)}
    </ul></nav>
  );
}

/** Stays beside the details on wide screens, so buying is never a scroll away. */
export function SideBuy({ p }: { p: Product }) {
  const { add, t } = useShop(), [busy, setBusy] = useState(false), choose = p.variant_count > 1 || p.kind === "kit";
  return (
    <aside aria-label="Buy this part" className="hidden lg:block">
      <div className="sticky top-[200px] space-y-3">
        <div data-fly-root className="panel p-5">
          <div className="flex items-center gap-4"><Picture image={p.image} alt="" art={p.art} className="size-18 shrink-0 rounded-md" sizes="72px" /><div className="min-w-0"><p className="line-clamp-2 font-medium leading-snug">{p.name}</p><Price price={p.price} regular={p.regular_price} className="mt-1" /></div></div>
          {choose ? <a href={p.kind === "kit" ? "#kit" : "#main"} className={buttonStyles({ block: true, className: "mt-4" })}><ArrowUp className="size-4" aria-hidden />{p.kind === "kit" ? "Change the parts" : "Choose options"}</a>
            : <Button block className="mt-4" busy={busy} disabled={!p.in_stock} onClick={async (e) => { const from = e.currentTarget; setBusy(true); await add({ variant_id: p.variant_id, qty: p.min_qty, name: p.name, from }); setBusy(false); }}><ShoppingCart className="size-4.5" aria-hidden />{p.in_stock ? t("add") : t("outOfStock")}</Button>}
        </div>
        <Link href={`/assistant?q=${encodeURIComponent(`What works well with the ${p.name}?`)}`} className="panel group flex items-center gap-3 p-4 transition hover:border-ink/30"><MessageSquareText className="size-5 text-link" aria-hidden /><span className="text-sm"><span className="block font-medium group-hover:text-link">Ask about this part</span><span className="text-muted">Wiring, ratings and what it fits</span></span></Link>
      </div>
    </aside>
  );
}
