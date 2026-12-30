"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiFail, message } from "@/lib/api";
import { translator, type Key } from "@/lib/i18n";
import type { Cart, Me, Store } from "@/lib/types";

type Ctx = {
  store: Store; t: (k: Key) => string; lang: string;
  me: Me | null | undefined; setMe: (m: Me | null) => void; googleEnabled: boolean; humanCheck: string;
  cart: Cart | null; setCart: (c: Cart) => void; add: (a: { variant_id: number; qty?: number; kit_config?: { variant_id: number; qty: number }[]; name: string; from?: HTMLElement | null }) => Promise<boolean>; addMany: (items: { variant_id: number; qty: number }[]) => Promise<boolean>;
  bump: number; cartOpen: boolean; setCartOpen: (v: boolean) => void;
  wish: Set<number>; toggleWish: (id: number, name: string) => void;
  compare: number[]; toggleCompare: (id: number) => void; clearCompare: () => void; recent: number[]; see: (id: number) => void;
};
const Shop = createContext<Ctx | null>(null);
export const useShop = () => { const c = useContext(Shop); if (!c) throw new Error("useShop outside ShopProvider"); return c; };

const read = (k: string): number[] => { try { const v = JSON.parse(localStorage.getItem(k) || "[]"); return Array.isArray(v) ? v.filter((x) => Number.isInteger(x)).slice(0, 60) : []; } catch { return []; } };
const write = (k: string, v: number[]) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private browsing: the list just does not persist */ } };

/** The picture of the product flies into the cart button, so it is obvious where it went. */
function fly(from: HTMLElement | null | undefined) {
  const target = [...document.querySelectorAll<HTMLElement>("[data-cart-target]")].find((x) => x.offsetParent !== null);
  const pic = from?.closest("[data-fly-root]")?.querySelector<HTMLElement>("[data-fly]") ?? null;
  if (!target || !pic || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const a = pic.getBoundingClientRect(), b = target.getBoundingClientRect(), ghost = pic.cloneNode(true) as HTMLElement;
  const size = Math.min(a.width, 160), x = a.left + (a.width - size) / 2, y = a.top + (a.height - size) / 2;
  Object.assign(ghost.style, { position: "fixed", left: `${x}px`, top: `${y}px`, width: `${size}px`, height: `${size}px`, zIndex: "80", pointerEvents: "none", margin: "0", borderRadius: "20px", viewTransitionName: "none" });
  ghost.setAttribute("aria-hidden", "true");
  document.body.append(ghost);
  const dx = b.left + b.width / 2 - x - size / 2, dy = b.top + b.height / 2 - y - size / 2;
  ghost.animate([{ transform: "none", opacity: 1 }, { transform: `translate(${dx * 0.45}px, ${dy * 0.45 - 70}px) scale(.62) rotate(8deg)`, opacity: 1, offset: 0.55 }, { transform: `translate(${dx}px, ${dy}px) scale(.12) rotate(18deg)`, opacity: 0.4 }],
    { duration: 620, easing: "cubic-bezier(.4,.1,.3,1)" }).finished.finally(() => ghost.remove());
}

export function ShopProvider({ store, lang, children }: { store: Store; lang: string; children: React.ReactNode }) {
  const [me, setMeState] = useState<Me | null | undefined>(undefined), [googleEnabled, setGoogle] = useState(false), [humanCheck, setHuman] = useState(""), [cart, setCart] = useState<Cart | null>(null);
  const [bump, setBump] = useState(0), [cartOpen, setCartOpen] = useState(false), [wish, setWish] = useState<Set<number>>(new Set()), [compare, setCompare] = useState<number[]>([]), [recent, setRecent] = useState<number[]>([]);
  const meRef = useRef<Me | null | undefined>(undefined);

  const loadWish = useCallback(async () => setWish(new Set((await api<{ id: number }[]>("GET", "/wishlist")).map((c) => c.id))), []);
  const setMe = useCallback((m: Me | null) => {
    meRef.current = m;
    setMeState(m);
    api<Cart>("GET", "/cart").then(setCart).catch(() => {}); // signing in merges the guest cart on the server
    if (m) (async () => { for (const id of read("wish")) await api("PUT", `/wishlist/${id}`).catch(() => {}); write("wish", []); await loadWish(); })().catch(() => {});
    else setWish(new Set(read("wish")));
  }, [loadWish]);

  useEffect(() => {
    // Lists kept in this browser are read once after hydration, because the server cannot see them.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setCompare(read("compare").slice(0, 4)); setRecent(read("recent"));
    api<{ user: Me | null; google_enabled: boolean; human_check: string }>("GET", "/auth/me").then((r) => { setGoogle(r.google_enabled); setHuman(r.human_check); setMe(r.user); }).catch(() => setMe(null));
  }, [setMe]);

  const add = useCallback<Ctx["add"]>(async ({ variant_id, qty = 1, kit_config, name, from }) => {
    try {
      fly(from);
      setCart(await api<Cart>("POST", "/cart/items", { body: { variant_id, qty, kit_config } }));
      setBump((n) => n + 1);
      toast.success(`${name} is in your cart`, { action: { label: "View cart", onClick: () => setCartOpen(true) } });
      return true;
    } catch (e) { toast.error(message(e)); return false; }
  }, []);
  const addMany = useCallback<Ctx["addMany"]>(async (items) => {
    try {
      const r = await api<{ cart: Cart; skipped: { message: string }[]; added: number }>("POST", "/cart/bulk", { body: { items } });
      setCart(r.cart); setBump((n) => n + 1);
      if (r.added) { toast.success(`${r.added} ${r.added === 1 ? "part is" : "parts are"} in your cart`); setCartOpen(true); }
      if (r.skipped.length) toast.warning(`${r.skipped.length} could not be added: ${r.skipped[0].message}`);
      return r.added > 0;
    } catch (e) { toast.error(message(e)); return false; }
  }, []);
  const toggleWish = useCallback((id: number, name: string) => {
    setWish((old) => {
      const has = old.has(id), next = new Set(old);
      if (has) next.delete(id); else next.add(id);
      if (meRef.current) api(has ? "DELETE" : "PUT", `/wishlist/${id}`).catch((e) => { toast.error(message(e)); loadWish().catch(() => {}); });
      else write("wish", [...next]);
      return next;
    });
    toast(wish.has(id) ? `${name} removed from your wishlist` : `${name} saved to your wishlist`);
  }, [loadWish, wish]);
  const toggleCompare = useCallback((id: number) => {
    const has = compare.includes(id);
    if (!has && compare.length >= 4) { toast.warning("You can compare up to four products. Remove one first."); return; }
    const next = has ? compare.filter((x) => x !== id) : [...compare, id];
    setCompare(next); write("compare", next);
  }, [compare]);
  const clearCompare = useCallback(() => { setCompare([]); write("compare", []); }, []);
  const see = useCallback((id: number) => { const next = [id, ...read("recent").filter((x) => x !== id)].slice(0, 12); write("recent", next); setRecent(next); }, []);

  const value = useMemo<Ctx>(() => ({ store, lang, t: translator(lang), me, setMe, googleEnabled, humanCheck, cart, setCart, add, addMany, bump, cartOpen, setCartOpen, wish, toggleWish, compare, toggleCompare, clearCompare, recent, see }),
    [store, lang, me, setMe, googleEnabled, humanCheck, cart, add, addMany, bump, cartOpen, wish, toggleWish, compare, toggleCompare, clearCompare, recent, see]);
  return <Shop.Provider value={value}>{children}</Shop.Provider>;
}

/** Runs an API action with a busy flag, and shows any error in place or as a toast. */
export function useAction() {
  const [busy, setBusy] = useState(false), [error, setError] = useState<ApiFail | null>(null);
  const run = useCallback(async <T,>(fn: () => Promise<T>, o: { quiet?: boolean } = {}): Promise<T | undefined> => {
    setBusy(true); setError(null);
    try { return await fn(); }
    catch (e) { const f = e instanceof ApiFail ? e : new ApiFail(0, "error", message(e)); setError(f); if (!o.quiet) toast.error(f.message); return undefined; }
    finally { setBusy(false); }
  }, []);
  return { busy, error, run, setError, errorFor: (field: string) => (error?.field === field ? error.message : null) };
}
