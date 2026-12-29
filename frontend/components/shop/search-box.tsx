"use client";
import { Clock, Search, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { api } from "@/lib/api";
import { cn, inr } from "@/lib/format";
import type { Card, Crumb } from "@/lib/types";
import { Picture } from "./bits";
import { useShop } from "./provider";

type Suggest = { products: Card[]; categories: Crumb[]; queries: string[] };
const past = (): string[] => { try { const v = JSON.parse(localStorage.getItem("searches") || "[]"); return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 6) : []; } catch { return []; } };
const IDEAS = ["ESP32 with Wi-Fi and Bluetooth", "12V motor for a small robot", "Sensor to detect obstacles", "Arduino kit below ₹1,500"];

/** Predictive search: a combobox that works with the keyboard and shows real products while you type. */
export function SearchBox({ autoFocus, onDone, className }: { autoFocus?: boolean; onDone?: () => void; className?: string }) {
  const { t } = useShop(), router = useRouter(), params = useSearchParams(), id = useId();
  const [q, setQ] = useState(params.get("q") ?? ""), [data, setData] = useState<Suggest | null>(null), [open, setOpen] = useState(false), [at, setAt] = useState(-1), [recent, setRecent] = useState<string[]>([]);
  const box = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const term = q.trim();
    if (term.length < 2) return;
    const c = new AbortController(), timer = setTimeout(() => api<Suggest>("GET", `/search/suggest?q=${encodeURIComponent(term)}`, { signal: c.signal }).then((r) => { setData(r); setAt(-1); }).catch(() => {}), 140);
    return () => { clearTimeout(timer); c.abort(); };
  }, [q]);
  useEffect(() => {
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const slash = (e: KeyboardEvent) => { if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement).tagName) && input.current?.offsetParent) { e.preventDefault(); input.current.focus(); } };
    addEventListener("pointerdown", away); addEventListener("keydown", slash);
    return () => { removeEventListener("pointerdown", away); removeEventListener("keydown", slash); };
  }, []);

  const go = (term: string) => {
    const v = term.trim();
    if (!v) return;
    try { localStorage.setItem("searches", JSON.stringify([v, ...past().filter((x) => x.toLowerCase() !== v.toLowerCase())].slice(0, 6))); } catch { /* not available */ }
    setQ(v); setOpen(false); input.current?.blur(); onDone?.();
    router.push(`/search?q=${encodeURIComponent(v)}`);
  };
  const typing = q.trim().length >= 2, live = typing ? data : null;
  const options: { key: string; act: () => void; node: React.ReactNode; group: string }[] = typing
    ? [
        ...(live?.queries ?? []).slice(0, 4).map((x) => ({ key: `q${x}`, group: "Searches", act: () => go(x), node: <><Search className="size-4 text-muted" aria-hidden />{x}</> })),
        ...(live?.categories ?? []).slice(0, 3).map((c) => ({ key: `c${c.slug}`, group: "Categories", act: () => { setOpen(false); onDone?.(); router.push(`/category/${c.slug}`); }, node: <><Search className="size-4 text-muted" aria-hidden />All {c.name}</> })),
        ...(live?.products ?? []).slice(0, 6).map((p) => ({ key: `p${p.id}`, group: "Products", act: () => { setOpen(false); onDone?.(); router.push(`/products/${p.slug}`); }, node: <><Picture image={p.image} alt="" art={p.art} className="size-11 shrink-0 rounded-md" sizes="44px" /><span className="min-w-0 flex-1"><span className="block truncate font-semibold">{p.name}</span><span className="font-mono text-xs text-muted">{p.sku}</span></span><b className="num">{inr(p.price)}</b></> })),
      ]
    : [...recent.map((x) => ({ key: `r${x}`, group: "Your searches", act: () => go(x), node: <><Clock className="size-4 text-muted" aria-hidden />{x}</> })), ...IDEAS.map((x) => ({ key: `i${x}`, group: "Try asking in plain words", act: () => go(x), node: <><Search className="size-4 text-muted" aria-hidden />{x}</> }))];
  const show = open && (options.length > 0 || (typing && live));
  const keys = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setOpen(true); setAt((n) => (options.length ? (n + (e.key === "ArrowDown" ? 1 : -1) + options.length + (n < 0 && e.key === "ArrowUp" ? 1 : 0)) % options.length : -1)); }
    else if (e.key === "Enter") { e.preventDefault(); if (at >= 0 && options[at]) options[at].act(); else go(q); }
    else if (e.key === "Escape") { setOpen(false); setAt(-1); }
  };
  return (
    <div ref={box} className={cn("relative", className)}>
      <form role="search" action="/search" onSubmit={(e) => { e.preventDefault(); go(q); }} className={cn("flex h-12 items-center overflow-hidden rounded-md border-2 border-brand bg-bg transition-shadow", open && "shadow-lift")}>
        <Search className="ml-3.5 size-5 shrink-0 text-muted" aria-hidden />
        <input ref={input} name="q" value={q} autoFocus={autoFocus} autoComplete="off" role="combobox" aria-expanded={!!show} aria-controls={`${id}-list`} aria-activedescendant={at >= 0 ? `${id}-${at}` : undefined} aria-autocomplete="list" aria-label={t("search")} placeholder={t("search")} maxLength={200}
          onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => { setRecent(past()); setOpen(true); }} onKeyDown={keys} className="h-full min-w-0 flex-1 bg-transparent px-3 outline-none placeholder:text-muted" />
        {q && <button type="button" onClick={() => { setQ(""); setData(null); input.current?.focus(); }} aria-label="Clear search" className="grid size-10 place-items-center text-muted hover:text-ink"><X className="size-4" /></button>}
        <button type="submit" className="h-full bg-brand px-6 font-semibold text-brand-ink transition hover:brightness-110">Search</button>
      </form>
      {show && (
        <div id={`${id}-list`} role="listbox" aria-label="Suggestions" className="absolute inset-x-0 top-full z-40 mt-2 max-h-[70dvh] animate-drop overflow-y-auto rounded-lg border bg-bg py-2 shadow-lift">
          {options.map((o, i) => (
            <div key={o.key}>
              {(i === 0 || options[i - 1].group !== o.group) && <div className="px-4 pb-1 pt-2 text-sm font-semibold text-muted" role="presentation">{o.group}</div>}
              <div id={`${id}-${i}`} role="option" aria-selected={at === i} onPointerDown={(e) => e.preventDefault()} onClick={o.act} onPointerMove={() => setAt(i)} className={cn("flex min-h-11 cursor-pointer items-center gap-3 px-4 py-1.5", at === i && "bg-tile")}>{o.node}</div>
            </div>
          ))}
          {typing && live && options.length === 0 && <p className="px-4 py-3 text-muted">Nothing matches yet. Press Enter to search everything, or ask the assistant.</p>}
        </div>
      )}
    </div>
  );
}
