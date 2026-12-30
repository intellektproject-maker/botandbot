"use client";
import { useEffect, useRef } from "react";
import { useShop } from "@/components/shop/provider";

type Turnstile = { render: (el: HTMLElement, o: Record<string, unknown>) => string; remove: (id: string) => void; reset: (id?: string) => void };
declare global { interface Window { turnstile?: Turnstile } }
let loading: Promise<Turnstile> | null = null;
const load = () => (loading ??= new Promise<Turnstile>((ok, no) => {
  const s = Object.assign(document.createElement("script"), { src: "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit", async: true });
  s.onload = () => (window.turnstile ? ok(window.turnstile) : no(new Error("Turnstile did not start")));
  s.onerror = () => { loading = null; no(new Error("Turnstile did not load")); };
  document.head.append(s);
}));

/** Cloudflare's check that a visitor is a person. It shows nothing to most people, and does nothing until the store has its keys. */
export function useHuman() {
  const { humanCheck } = useShop(), box = useRef<HTMLDivElement>(null), token = useRef(""), id = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (!humanCheck || !box.current) return;
    let gone = false;
    load().then((t) => { if (!gone && box.current) id.current = t.render(box.current, { sitekey: humanCheck, appearance: "interaction-only", callback: (x: string) => { token.current = x; }, "expired-callback": () => { token.current = ""; } }); }).catch(() => {});
    return () => { gone = true; if (id.current) window.turnstile?.remove(id.current); id.current = undefined; };
  }, [humanCheck]);
  return {
    widget: humanCheck ? <div ref={box} /> : null,
    /** A token works once, so ask for a new one as soon as this one is used. */
    headers: (): Record<string, string> => { const x = token.current; token.current = ""; if (id.current) setTimeout(() => window.turnstile?.reset(id.current), 1500); return x ? { "X-Human-Check": x } : {}; },
  };
}
