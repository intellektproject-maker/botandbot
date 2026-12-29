"use client";
import { Check, Eye, LoaderCircle, Scale, ShoppingCart } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useState, ViewTransition } from "react";
import { cn } from "@/lib/format";
import type { Card } from "@/lib/types";
import { Badge, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Picture, Price, Stars, WishButton } from "./bits";
import { useShop } from "./provider";
import { QuickView } from "./quick-view";

export function ProductCard({ p, priority, shelf }: { p: Card; priority?: boolean; shelf?: string }) {
  const { add, t, compare, toggleCompare } = useShop(), [state, setState] = useState<"idle" | "busy" | "done">("idle"), [quick, setQuick] = useState(false);
  const choose = p.variant_count > 1 || p.kind === "kit", on = compare.includes(p.id);
  const quickAdd = async (e: React.MouseEvent<HTMLButtonElement>) => {
    const from = e.currentTarget;
    if (choose) { setQuick(true); return; }
    setState("busy");
    const ok = await add({ variant_id: p.variant_id, qty: p.min_qty, name: p.name, from });
    setState(ok ? "done" : "idle");
    if (ok) setTimeout(() => setState("idle"), 1400);
  };
  const tool = "hidden size-9 place-items-center rounded-md border bg-bg/95 transition hover:border-ink/40 sm:grid";
  return (
    <article data-fly-root className="card group panel relative flex h-full flex-col overflow-hidden transition-[box-shadow,border-color] duration-300 hover:border-ink/20 hover:shadow-lift">
      <div className="relative">
        <Link href={`/products/${p.slug}`} aria-label={p.name} tabIndex={-1} className="relative block">
          <ViewTransition name={shelf ? undefined : `product-${p.id}`} share="auto" default="none"><Picture image={p.image} alt={p.image_alt} art={p.art} priority={priority} zoom className={cn("aspect-square rounded-none", !p.in_stock && "opacity-55")} /></ViewTransition>
          {p.image_2 && <Image src={p.image_2} alt="" fill sizes="(min-width:1024px) 300px, 48vw" className="hidden bg-tile object-contain p-3 opacity-0 transition-opacity duration-300 group-hover:opacity-100 sm:block" />}
        </Link>
        <div className="pointer-events-none absolute left-2 top-2 flex flex-col items-start gap-1 sm:left-3 sm:top-3">
          {p.discount_pct > 0 && <Badge tone="brand" className="num text-xs">{p.discount_pct}% off</Badge>}
          {p.is_new && !p.discount_pct && <Badge className="bg-ink text-xs text-bg">New</Badge>}
        </div>
        <div className="absolute right-2 top-2 flex flex-col gap-1.5 transition duration-200 sm:right-3 sm:top-3 sm:translate-x-1 sm:opacity-0 sm:group-focus-within:translate-x-0 sm:group-focus-within:opacity-100 sm:group-hover:translate-x-0 sm:group-hover:opacity-100">
          <WishButton id={p.id} name={p.name} />
          <button type="button" onClick={() => setQuick(true)} aria-label={`Quick view of ${p.name}`} className={tool}><Eye className="size-4.5" aria-hidden /></button>
          <button type="button" aria-pressed={on} onClick={() => toggleCompare(p.id)} aria-label={`Compare ${p.name}`} className={cn(tool, on && "border-brand text-link")}><Scale className="size-4.5" aria-hidden /></button>
        </div>
      </div>
      <div className="flex flex-1 flex-col p-3 sm:p-4">
        <p className="truncate font-mono text-xs text-muted">{p.sku}</p>
        <h3 className="mt-1 line-clamp-2 min-h-[2.75em] font-sans text-[15px] font-medium leading-snug tracking-normal [font-stretch:normal]"><Link href={`/products/${p.slug}`} className="hover:text-link">{p.name}</Link></h3>
        <p className="mt-1.5 min-h-5 truncate text-[13px] text-muted" title={p.key_specs.map((s) => `${s.label}: ${s.value}`).join(", ")}>{p.key_specs.map((s) => s.value).join("  ·  ")}</p>
        <p className="mt-1 flex min-h-5 flex-wrap items-center gap-x-3 text-[13px]"><span className={cn("inline-flex items-center gap-1.5 font-medium", !p.in_stock ? "text-muted" : p.low_stock ? "text-warn" : "text-ok")}><span aria-hidden className="size-1.5 rounded-full bg-current" />{!p.in_stock ? t("outOfStock") : p.low_stock ? `Only ${p.stock} left` : t("inStock")}</span>{p.rating_count > 0 && <Stars value={p.rating} count={p.rating_count} />}</p>
        <div className="mt-auto pt-2.5">
          <Price price={p.price} regular={p.regular_price} /><p className="text-xs text-muted">incl. GST</p>
          <button type="button" onClick={quickAdd} disabled={!p.in_stock || state === "busy"} aria-label={`${!p.in_stock ? t("outOfStock") : choose ? "Choose options" : t("add")}: ${p.name}`}
            className={cn("mt-3 inline-flex h-10 w-full items-center justify-center gap-2 rounded-md border border-brand text-sm font-semibold text-link transition hover:bg-brand hover:text-white active:scale-[.98] disabled:border-line disabled:bg-tile disabled:text-muted", state === "done" && "border-ok bg-ok text-white dark:text-navy")}>
            {state === "done" ? <><Check className="size-4 animate-pop" aria-hidden />Added</> : !p.in_stock ? t("outOfStock") : choose ? "Choose options" : <>{state === "busy" ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : <ShoppingCart className="size-4" aria-hidden />}{t("add")}</>}
          </button>
        </div>
      </div>
      {quick && <QuickView slug={p.slug} card={p} open={quick} onOpenChange={setQuick} />}
    </article>
  );
}

/** One product per line with its facts in view, for people who choose by numbers. */
export function ProductRow({ p }: { p: Card }) {
  const { add, t, compare, toggleCompare } = useShop(), [busy, setBusy] = useState(false), choose = p.variant_count > 1 || p.kind === "kit", on = compare.includes(p.id);
  return (
    <article data-fly-root className="card group panel flex gap-4 p-3 transition-[box-shadow,border-color] hover:border-ink/20 hover:shadow-lift sm:gap-6 sm:p-4">
      <Link href={`/products/${p.slug}`} tabIndex={-1} aria-hidden className="shrink-0"><Picture image={p.image} alt="" art={p.art} zoom className="size-28 rounded-md sm:size-36" sizes="144px" /></Link>
      <div className="grid min-w-0 flex-1 content-center gap-x-8 gap-y-3 md:grid-cols-[minmax(0,1fr)_200px]">
        <div className="min-w-0">
          <p className="font-mono text-xs text-muted">{p.sku}</p><h3 className="mt-0.5 font-sans text-[17px] font-medium leading-snug tracking-normal [font-stretch:normal]"><Link href={`/products/${p.slug}`} className="hover:text-link">{p.name}</Link></h3>
          <p className="mt-1 line-clamp-2 text-sm text-muted">{p.short_description}</p>
          {p.key_specs.length > 0 && <dl className="mt-2.5 flex flex-wrap gap-x-6 gap-y-1 text-sm">{p.key_specs.map((s) => <div key={s.label} className="flex gap-1.5"><dt className="text-muted">{s.label}</dt><dd className="font-medium">{s.value}</dd></div>)}</dl>}
        </div>
        <div className="flex flex-col justify-center">
          <Price price={p.price} regular={p.regular_price} /><p className={cn("text-[13px] font-medium", !p.in_stock ? "text-muted" : p.low_stock ? "text-warn" : "text-ok")}>{!p.in_stock ? t("outOfStock") : p.low_stock ? `Only ${p.stock} left` : t("inStock")}</p>
          <div className="mt-2.5 flex gap-2">{choose ? <Button asChild size="sm" className="flex-1"><Link href={`/products/${p.slug}`}>Choose options</Link></Button> : <Button size="sm" className="flex-1" busy={busy} disabled={!p.in_stock} onClick={async (e) => { const from = e.currentTarget; setBusy(true); await add({ variant_id: p.variant_id, qty: p.min_qty, name: p.name, from }); setBusy(false); }}>{t("add")}</Button>}<WishButton id={p.id} name={p.name} /><button type="button" aria-pressed={on} onClick={() => toggleCompare(p.id)} aria-label={`Compare ${p.name}`} className={cn("grid size-9 place-items-center rounded-md border transition hover:border-ink/40", on && "border-brand text-link")}><Scale className="size-4.5" aria-hidden /></button></div>
        </div>
      </div>
    </article>
  );
}

export const CardSkeleton = () => <div className="panel overflow-hidden"><Skeleton className="aspect-square rounded-none" /><div className="p-4"><Skeleton className="h-3 w-2/5" /><Skeleton className="mt-3 h-4 w-4/5" /><Skeleton className="mt-6 h-10" /></div></div>;
export const Grid = ({ children, className }: { children: React.ReactNode; className?: string }) => <div className={cn("grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4", className)}>{children}</div>;
