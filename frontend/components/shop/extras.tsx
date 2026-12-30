"use client";
import { X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import Script from "next/script";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Card } from "@/lib/types";
import { Picture } from "./bits";
import { useShop } from "./provider";
import { Shelf } from "./shelf";

declare global { interface Window { dataLayer?: unknown[]; gtag?: (...a: unknown[]) => void } }

/** Google Analytics loads only after the visitor says yes, and never on private pages. */
export function Analytics({ nonce }: { nonce?: string }) {
  const { store } = useShop(), id = store.seo.ga_measurement_id, path = usePathname(), [choice, setChoice] = useState<string | null>("unknown");
  useEffect(() => { try { setChoice(localStorage.getItem("analytics")); } catch { setChoice("no"); } }, []); // eslint-disable-line react-hooks/set-state-in-effect
  useEffect(() => { const ask = () => { try { if (localStorage.getItem("analytics") === "yes") for (const c of document.cookie.split("; ")) if (c.startsWith("_ga")) document.cookie = `${c.split("=")[0]}=; Max-Age=0; path=/; domain=.${location.hostname.replace(/^www\./, "")}`; } catch { /* not available */ } setChoice(null); }; window.addEventListener("cookie-settings", ask); return () => window.removeEventListener("cookie-settings", ask); }, []);
  const hidden = /^\/(account|checkout|order|admin|login|register|quotations|reset-password|verify-email)/.test(path);
  useEffect(() => { if (id && choice === "yes" && !hidden) window.gtag?.("event", "page_view", { page_path: path }); }, [id, choice, hidden, path]);
  if (!/^G-[A-Z0-9]+$/.test(id)) return null;
  const pick = (v: string) => { try { localStorage.setItem("analytics", v); } catch { /* not available */ } setChoice(v); if (v === "no" && window.gtag) window.location.reload(); };
  if (choice === "yes") return hidden ? null : <><Script nonce={nonce} src={`https://www.googletagmanager.com/gtag/js?id=${id}`} strategy="lazyOnload" /><Script nonce={nonce} id="ga" strategy="lazyOnload">{`window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};gtag('js',new Date());gtag('config','${id}',{send_page_view:true,allow_google_signals:false});`}</Script></>;
  if (choice !== null) return null;
  return (
    <section aria-label="Cookie choice" className="fixed inset-x-3 bottom-20 z-40 mx-auto max-w-xl animate-up rounded-lg border bg-bg p-4 shadow-2xl lg:bottom-4">
      <p>May we use analytics cookies to see which pages help people? The store works the same either way. <Link href="/privacy-policy" className="link">Privacy policy</Link></p>
      <div className="mt-3 flex gap-2"><Button size="sm" variant="outline" className="flex-1" onClick={() => pick("no")}>No, thanks</Button><Button size="sm" variant="outline" className="flex-1" onClick={() => pick("yes")}>Allow analytics</Button></div>
    </section>
  );
}

export function CompareBar() {
  const { compare, toggleCompare, clearCompare } = useShop(), path = usePathname(), [cards, setCards] = useState<Card[]>([]), key = compare.join(",");
  useEffect(() => { if (key) api<Card[]>("GET", `/products/by-ids?ids=${key}`).then(setCards).catch(() => {}); }, [key]);
  const live = cards.filter((c) => compare.includes(c.id));
  if (!live.length || /^\/(compare|checkout|cart|account|admin|products\/)/.test(path)) return null;
  return (
    <section aria-label="Products to compare" className="no-print fixed inset-x-0 bottom-15 z-30 animate-up border-t bg-bg/95 backdrop-blur lg:bottom-0">
      <div className="wrap flex items-center gap-3 py-2.5">
        <ul className="flex flex-1 gap-2 overflow-x-auto">{live.map((c) => <li key={c.id} className="relative shrink-0"><Picture image={c.image} alt={c.name} art={c.art} className="size-13 rounded-md" sizes="52px" /><button type="button" onClick={() => toggleCompare(c.id)} aria-label={`Remove ${c.name}`} className="absolute -right-1 -top-1 grid size-6 place-items-center rounded-full border bg-bg"><X className="size-3.5" /></button></li>)}</ul>
        <Button variant="ghost" size="sm" onClick={clearCompare}>Clear</Button>
        <Button asChild size="sm"><Link href={`/compare?ids=${key}`}>Compare {live.length}</Link></Button>
      </div>
    </section>
  );
}

export function RecentlyViewed({ except }: { except?: number }) {
  const { recent } = useShop(), [cards, setCards] = useState<Card[]>([]), key = recent.filter((x) => x !== except).join(",");
  useEffect(() => { if (key) api<Card[]>("GET", `/products/by-ids?ids=${key}`).then(setCards).catch(() => {}); }, [key]);
  return cards.length > 1 ? <Shelf title="Recently viewed" items={cards.filter((c) => c.id !== except)} /> : null;
}
export function Seen({ id }: { id: number }) {
  const { see } = useShop();
  useEffect(() => see(id), [id, see]);
  return null;
}
