"use client";
import { ArrowRight, Clock, CornerDownLeft, FolderOpen, MessageSquareText, Search, TrendingUp, Wrench, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Skeleton } from "@/components/ui/bits";
import { AnimatePresence, m } from "@/components/ui/motion";
import { api } from "@/lib/api";
import { cn, inr } from "@/lib/format";
import type { Card, Crumb } from "@/lib/types";
import { Picture } from "./bits";
import { useShop } from "./provider";

type Suggest = { products: Card[]; categories: Crumb[]; queries: string[] };
type Option = { key: string; act: () => void; node: React.ReactNode; group: string; wide?: boolean };
const past = (): string[] => { try { const v = JSON.parse(localStorage.getItem("searches") || "[]"); return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 6) : []; } catch { return []; } };
const IDEAS = ["ESP32 with Wi-Fi and Bluetooth", "12V motor for a small robot", "Sensor to detect obstacles", "Arduino kit below ₹1,500"];
const HINTS = ["a part, SKU or project", "“ESP32 with Bluetooth”", "“12V motor for a robot”", "“sensor to detect obstacles”"];

/** Marks the words you typed inside a suggestion. */
function Hit({ text, q }: { text: string; q: string }) {
  const words = q.trim().split(/\s+/).filter((w) => w.length > 1).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return text;
  return text.split(new RegExp(`(${words.join("|")})`, "ig")).map((x, i) => (i % 2 ? <mark key={i} className="bg-transparent font-bold text-link">{x}</mark> : x));
}

/** The prompt inside the empty field changes now and then, to show that plain words work too. */
function Hint({ word }: { word: string }) {
  const [i, setI] = useState(0);
  useEffect(() => { if (matchMedia("(prefers-reduced-motion: reduce)").matches) return; const id = setInterval(() => setI((n) => (n + 1) % HINTS.length), 3600); return () => clearInterval(id); }, []);
  return <span aria-hidden className="pointer-events-none absolute inset-0 flex items-center overflow-hidden whitespace-nowrap px-3 text-muted">{word}&nbsp;<AnimatePresence mode="wait" initial={false}><m.span key={i} initial={{ y: 14, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: -14, opacity: 0 }}>{HINTS[i]}</m.span></AnimatePresence></span>;
}

/** Predictive search: a combobox that works with the keyboard and shows real products while you type. */
export function SearchBox({ autoFocus, onDone, className }: { autoFocus?: boolean; onDone?: () => void; className?: string }) {
  const { t, lang } = useShop(), router = useRouter(), params = useSearchParams(), id = useId();
  const [q, setQ] = useState(params.get("q") ?? ""), [data, setData] = useState<(Suggest & { q: string }) | null>(null), [open, setOpen] = useState(false), [at, setAt] = useState(-1), [recent, setRecent] = useState<string[]>([]);
  const box = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null), term = q.trim();

  useEffect(() => {
    if (term.length < 2) return;
    const c = new AbortController(), timer = setTimeout(() => api<Suggest>("GET", `/search/suggest?q=${encodeURIComponent(term)}`, { signal: c.signal }).then((r) => { setData({ ...r, q: term }); setAt(-1); }).catch(() => {}), 140);
    return () => { clearTimeout(timer); c.abort(); };
  }, [term]);
  useEffect(() => {
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const slash = (e: KeyboardEvent) => { if (((e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement).tagName) && !(e.target as HTMLElement).isContentEditable) || (e.key === "k" && (e.ctrlKey || e.metaKey))) && input.current?.offsetParent) { e.preventDefault(); input.current.focus(); } };
    addEventListener("pointerdown", away); addEventListener("keydown", slash);
    return () => { removeEventListener("pointerdown", away); removeEventListener("keydown", slash); };
  }, []);

  const leave = (to: string) => { setOpen(false); input.current?.blur(); onDone?.(); router.push(to); };
  const go = (text: string) => {
    const v = text.trim();
    if (!v) return;
    try { localStorage.setItem("searches", JSON.stringify([v, ...past().filter((x) => x.toLowerCase() !== v.toLowerCase())].slice(0, 6))); } catch { /* not available */ }
    setQ(v); leave(`/search?q=${encodeURIComponent(v)}`);
  };
  const forget = () => { try { localStorage.removeItem("searches"); } catch { /* not available */ } setRecent([]); };
  const typing = term.length >= 2, live = typing ? data : null, waiting = typing && data?.q !== term;
  const row = (Icon: typeof Search, text: React.ReactNode) => <><Icon className="size-4 shrink-0 text-muted" aria-hidden /><span className="min-w-0 flex-1 truncate">{text}</span></>;
  const options: Option[] = typing
    ? [
        ...(live?.queries ?? []).slice(0, 5).map((x): Option => ({ key: `q${x}`, group: "Suggestions", act: () => go(x), node: row(Search, <Hit text={x} q={term} />) })),
        ...(live?.categories ?? []).slice(0, 4).map((c): Option => ({ key: `c${c.slug}`, group: "Categories", act: () => leave(`/category/${c.slug}`), node: row(FolderOpen, <Hit text={c.name} q={term} />) })),
        ...(live && !live.queries.length ? [{ key: "all", group: "Suggestions", act: () => go(q), node: row(Search, <>Everything about <b className="text-link">{term}</b></>) }] : []),
        { key: "ask", group: "Not sure what you need?", act: () => leave(`/assistant?q=${encodeURIComponent(term)}`), node: row(MessageSquareText, "Ask the assistant") },
        { key: "plan", group: "Not sure what you need?", act: () => leave(`/project-builder?idea=${encodeURIComponent(term)}`), node: row(Wrench, "Plan a project with it") },
        ...(live?.products ?? []).slice(0, 6).map((p): Option => ({ key: `p${p.id}`, group: "Products", wide: true, act: () => leave(`/products/${p.slug}`), node: <><Picture image={p.image} alt="" art={p.art} className="size-13 shrink-0 rounded-md" sizes="52px" /><span className="min-w-0 flex-1"><span className="block truncate font-medium"><Hit text={p.name} q={term} /></span><span className="block truncate text-[13px] text-muted">{p.key_specs.map((s) => s.value).join(", ") || p.sku}</span></span><span className="text-right"><b className="num block">{inr(p.price)}</b><span className={cn("text-xs font-medium", p.in_stock ? "text-ok" : "text-muted")}>{p.in_stock ? "In stock" : "Out of stock"}</span></span></> })),
      ]
    : [...recent.map((x): Option => ({ key: `r${x}`, group: "Your searches", act: () => go(x), node: row(Clock, x) })), ...IDEAS.map((x): Option => ({ key: `i${x}`, group: "Try asking in plain words", wide: recent.length > 0, act: () => go(x), node: row(TrendingUp, x) }))];
  const keys = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setOpen(true); setAt((n) => (options.length ? (n + (e.key === "ArrowDown" ? 1 : -1) + options.length + (n < 0 && e.key === "ArrowUp" ? 1 : 0)) % options.length : -1)); }
    else if (e.key === "Enter") { e.preventDefault(); if (open && at >= 0 && options[at]) options[at].act(); else go(q); }
    else if (e.key === "Escape") { setOpen(false); setAt(-1); }
  };
  const two = typing ? waiting || !!live?.products.length : recent.length > 0;
  return (
    <div ref={box} className={cn("relative", className)}>
      <form role="search" action="/search" onSubmit={(e) => { e.preventDefault(); go(q); }} className={cn("flex h-12 items-center overflow-hidden rounded-md border-2 border-brand bg-bg transition-shadow", open && "shadow-lift")}>
        <Search className="ml-3.5 size-5 shrink-0 text-muted" aria-hidden />
        <span className="relative h-full min-w-0 flex-1">
          {!q && (lang === "en" ? <Hint word="Search for" /> : <span aria-hidden className="pointer-events-none absolute inset-0 flex items-center truncate px-3 text-muted">{t("search")}</span>)}
          <input ref={input} name="q" value={q} autoFocus={autoFocus} autoComplete="off" role="combobox" aria-expanded={open} aria-controls={`${id}-list`} aria-activedescendant={at >= 0 ? `${id}-${at}` : undefined} aria-autocomplete="list" aria-label={t("search")} maxLength={200}
            onChange={(e) => { setQ(e.target.value); setOpen(true); setAt(-1); }} onFocus={() => { setRecent(past()); setOpen(true); }} onKeyDown={keys} className="relative size-full bg-transparent px-3 outline-none" />
        </span>
        {q ? <button type="button" onClick={() => { setQ(""); setData(null); input.current?.focus(); }} aria-label="Clear search" className="grid size-10 place-items-center text-muted hover:text-ink"><X className="size-4" /></button>
          : !onDone && <kbd aria-hidden className="mr-3 hidden rounded-sm border px-1.5 font-mono text-xs leading-5 text-muted xl:block">/</kbd>}
        <button type="submit" className="h-full bg-brand px-5 font-semibold text-brand-ink transition hover:brightness-110 sm:px-6">Search</button>
      </form>
      <AnimatePresence>
        {open && (
          <m.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6, transition: { duration: 0.12 } }} className={cn("inset-x-0 top-full z-50 mt-2 overflow-hidden bg-bg", onDone ? "relative" : "absolute rounded-lg border shadow-lift")}>
            <div id={`${id}-list`} role="listbox" aria-label="Suggestions" className={cn("max-h-[70dvh] overflow-y-auto", !onDone && "p-2 pt-3", two && "lg:grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:gap-2")}>
              <div role="presentation" className={cn(two && !onDone && "lg:border-r lg:pr-2")}><Options wide={false} {...{ options, id, at, setAt, typing }} /></div>
              <div role="presentation" className="mt-3 lg:mt-0">
                {waiting && !live?.products.length ? <div role="presentation"><div className="px-3 pb-1.5 text-[13px] font-semibold text-muted">Products</div>{[0, 1, 2].map((i) => <div key={i} className="flex items-center gap-3 px-3 py-1.5"><Skeleton className="size-13" /><span className="flex-1 space-y-2"><Skeleton className="h-3.5 w-3/5" /><Skeleton className="h-3 w-2/5" /></span></div>)}</div>
                  : typing && !live?.products.length ? <p className="px-3 py-2 text-muted">No product name matches yet. Press Enter to search descriptions and specifications too.</p>
                  : <Options wide {...{ options, id, at, setAt, typing }} />}
              </div>
            </div>
            {!typing && recent.length > 0 && <button type="button" onClick={forget} className="w-full border-t px-5 py-2.5 text-left text-sm font-medium text-muted hover:text-ink">Clear your searches</button>}
            {typing && <button type="button" tabIndex={-1} onPointerDown={(e) => e.preventDefault()} onClick={() => go(q)} className="flex w-full items-center gap-2 border-t bg-surface px-5 py-3 text-left text-sm font-semibold text-link hover:bg-tile">All results for “{term}”<ArrowRight className="size-4" aria-hidden /><span className="ml-auto hidden items-center gap-1.5 font-normal text-muted lg:inline-flex"><CornerDownLeft className="size-3.5" aria-hidden />Enter</span></button>}
          </m.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/** One column of the panel. */
function Options({ options, wide, id, at, setAt, typing }: { options: Option[]; wide: boolean; id: string; at: number; setAt: (n: number) => void; typing: boolean }) {
  return options.map((o, i) => ({ o, i })).filter(({ o }) => !!o.wide === wide).map(({ o, i }, n, all) => (
    <div key={o.key} role="presentation">
      {(n === 0 || all[n - 1].o.group !== o.group) && <div className={cn("px-3 pb-1.5 text-[13px] font-semibold text-muted", n > 0 && "mt-3")} role="presentation">{o.group}</div>}
      <div id={`${id}-${i}`} role="option" aria-selected={at === i} onPointerDown={(e) => e.preventDefault()} onClick={o.act} onPointerMove={() => setAt(i)} className={cn("flex cursor-pointer items-center gap-3 rounded-md px-3 transition-colors", wide && typing ? "min-h-16 py-1.5" : "min-h-10", at === i && "bg-tile")}>{o.node}</div>
    </div>
  ));
}
