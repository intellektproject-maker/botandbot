"use client";
import { Heart, Minus, Plus, Scale, Star } from "lucide-react";
import Image from "next/image";
import { useEffect, useState } from "react";
import { studio } from "@/components/art";
import { cn, inr } from "@/lib/format";
import { useShop } from "./provider";

/** For the picture a page opens with. */
export const EAGER = { loading: "eager", fetchPriority: "high" } as const;
/** A photo when there is one, otherwise the studio picture of that kind of part. Both sit on the same quiet tile. */
export function Picture({ image, alt, art, className, sizes = "(min-width:1024px) 280px, 45vw", priority, zoom }: { image: string | null; alt: string; art: string; className?: string; sizes?: string; priority?: boolean; zoom?: boolean }) {
  return (
    <span data-fly className={cn("relative block overflow-hidden rounded-md bg-tile", className)}>
      <Image src={image || studio(art)} alt={alt} fill sizes={sizes} {...(priority && EAGER)} className={cn("object-contain", image ? "p-[5%] mix-blend-multiply dark:mix-blend-normal" : "p-[4%]", zoom && "shot")} />
    </span>
  );
}

export function Price({ price, regular, size = "md", className }: { price: string; regular?: string; size?: "sm" | "md" | "xl"; className?: string }) {
  const off = regular && Number(regular) > Number(price);
  return (
    <span className={cn("num flex flex-wrap items-baseline gap-x-2", className)}>
      <span className={cn("font-bold tracking-tight", size === "xl" ? "text-[2.125rem] leading-none" : size === "md" ? "text-lg" : "text-[length:var(--body)]")}><span className="sr-only">Price </span>{inr(price)}</span>
      {off && <span className={cn("text-muted", size === "xl" ? "text-lg" : "text-sm")}><span className="sr-only">Regular price </span><s>{inr(regular)}</s></span>}
    </span>
  );
}

export function Stars({ value, count }: { value: string | number; count?: number }) {
  const v = Number(value);
  return <span className="inline-flex items-center gap-1 text-sm text-muted"><Star className="size-4 fill-star text-star" aria-hidden /><span className="num"><span className="sr-only">Rated </span>{v.toFixed(1)}</span>{count !== undefined && <span>({count})</span>}</span>;
}

export function Qty({ value, min = 1, max, onChange, label, small, disabled }: { value: number; min?: number; max: number; onChange: (n: number) => void; label: string; small?: boolean; disabled?: boolean }) {
  const [text, setText] = useState(String(value));
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => setText(String(value)), [value]);
  const set = (n: number) => { const v = Math.max(min, Math.min(max, Number.isFinite(n) ? Math.round(n) : min)); setText(String(v)); if (v !== value) onChange(v); };
  const btn = cn("grid shrink-0 place-items-center text-ink transition hover:bg-tile disabled:opacity-35 disabled:hover:bg-transparent", small ? "size-9" : "size-11");
  return (
    <div role="group" aria-label={label} className="inline-flex w-fit items-center overflow-hidden rounded-md border border-line bg-bg">
      <button type="button" className={btn} onClick={() => set(value - 1)} disabled={disabled || value <= min} aria-label="One fewer"><Minus className="size-4" /></button>
      <input inputMode="numeric" value={text} disabled={disabled} aria-label={`${label}: quantity`} onChange={(e) => setText(e.target.value.replace(/\D/g, "").slice(0, 6))} onBlur={() => set(Number(text))} onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), set(Number(text)))} className={cn("num bg-transparent text-center font-semibold outline-none focus:bg-tile", small ? "h-9 w-10" : "h-11 w-12")} />
      <button type="button" className={btn} onClick={() => set(value + 1)} disabled={disabled || value >= max} aria-label="One more"><Plus className="size-4" /></button>
    </div>
  );
}

export function WishButton({ id, name, className, withText }: { id: number; name: string; className?: string; withText?: boolean }) {
  const { wish, toggleWish } = useShop(), on = wish.has(id);
  return (
    <button type="button" aria-pressed={on} aria-label={withText ? undefined : `Save ${name}`} onClick={(e) => { e.preventDefault(); toggleWish(id, name); }}
      className={cn("inline-flex items-center justify-center gap-2 transition active:scale-90", withText ? "h-11 rounded-md px-3 font-semibold hover:bg-tile" : "size-9 rounded-md border bg-bg/95 hover:border-ink/40", className)}>
      <Heart key={String(on)} className={cn("size-5", on && "animate-pop fill-bad text-bad")} aria-hidden />{withText && (on ? "Saved" : "Save")}
    </button>
  );
}
export function CompareButton({ id, name, className }: { id: number; name: string; className?: string }) {
  const { compare, toggleCompare } = useShop(), on = compare.includes(id);
  return <button type="button" aria-pressed={on} onClick={() => toggleCompare(id)} aria-label={`Compare ${name}`} className={cn("inline-flex h-11 items-center gap-2 rounded-md px-3 font-semibold transition hover:bg-tile active:scale-95", on && "text-link", className)}><Scale className="size-5" aria-hidden />{on ? "Added to compare" : "Compare"}</button>;
}
