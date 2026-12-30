"use client";
import { BellRing, CircleCheck, MapPin, ShoppingCart, Truck, Zap } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Badge, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, inr, pct, plural } from "@/lib/format";
import type { Delivery, Product, Variant } from "@/lib/types";
import { CompareButton, Price, Qty, WishButton } from "./bits";
import { useAction, useShop } from "./provider";

export type KitConfig = { config: { variant_id: number; qty: number }[]; price: number; regular: number; stock: number };

/** Price at a quantity, for display. The cart always recalculates it on the server. */
const unitAt = (v: Variant, qty: number) => v.tiers.reduce((best, t) => (qty >= t.min_qty ? Math.min(best, Number(t.unit_price)) : best), Number(v.price));

export function BuyBox({ p, compact, kit, onAdded }: { p: Product; compact?: boolean; kit?: KitConfig; onAdded?: () => void }) {
  const { add, t, setCartOpen } = useShop(), router = useRouter();
  const [vid, setVid] = useState(p.variant_id), v = p.variants.find((x) => x.id === vid) ?? p.variants[0];
  const [qty, setQty] = useState(v.min_qty), [busy, setBusy] = useState<"" | "add" | "buy">(""), [stuck, setStuck] = useState(false), anchor = useRef<HTMLDivElement>(null);
  const names = useMemo(() => [...new Set(p.variants.flatMap((x) => Object.keys(x.options)))], [p.variants]);
  const stock = kit ? kit.stock : v.stock, max = Math.max(v.min_qty, Math.min(v.max_qty, stock)), ok = stock >= v.min_qty;
  const unit = kit ? kit.price : unitAt(v, qty), regular = kit ? kit.regular : Number(v.regular_price);

  useEffect(() => {
    if (compact || !anchor.current) return;
    const io = new IntersectionObserver(([e]) => setStuck(!e.isIntersecting && e.boundingClientRect.top < 0));
    io.observe(anchor.current);
    return () => io.disconnect();
  }, [compact]);
  const choose = (name: string, value: string) => {
    const want: Record<string, string> = { ...v.options, [name]: value };
    const best = p.variants.find((x) => names.every((n) => x.options[n] === want[n])) ?? p.variants.find((x) => x.options[name] === value);
    if (best) { setVid(best.id); setQty(best.min_qty); }
  };
  const go = async (kind: "add" | "buy", from: HTMLElement) => {
    setBusy(kind);
    const done = await add({ variant_id: v.id, qty, kit_config: kit?.config, name: p.name, from });
    setBusy("");
    if (done && kind === "buy") { setCartOpen(false); router.push("/checkout"); }
    if (done) onAdded?.();
  };
  const buttons = (small?: boolean) => (
    <>
      <Button className={small ? "flex-1 px-3" : "w-full min-[420px]:w-auto min-[420px]:flex-1"} size={small ? "md" : "lg"} busy={busy === "add"} disabled={!!busy} onClick={(e) => go("add", e.currentTarget)}><ShoppingCart className="size-5" aria-hidden />{t("add")}</Button>
      <Button className={small ? "flex-1 px-3" : "w-full min-[420px]:w-auto min-[420px]:flex-1"} size={small ? "md" : "lg"} variant="dark" busy={busy === "buy"} disabled={!!busy} onClick={(e) => go("buy", e.currentTarget)}><Zap className="size-5" aria-hidden />{t("buy")}</Button>
    </>
  );
  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2" aria-live="polite">
        <Price price={String(unit)} regular={String(regular)} size="xl" />
        {regular > unit && <Badge tone="ok" className="num">Save {inr(regular - unit)}</Badge>}
        {p.promo_label && <Badge tone="warn">{p.promo_label}</Badge>}
      </div>
      <p className="mt-1.5 text-sm text-muted">Includes {pct(p.gst_rate)}% GST. Delivery is calculated at checkout.</p>

      {names.map((n) => (
        <fieldset key={n} className="mt-5">
          <legend className="mb-2 text-sm font-semibold">{n}: <span className="font-normal text-muted">{v.options[n]}</span></legend>
          <div className="flex flex-wrap gap-2">
            {[...new Set(p.variants.map((x) => x.options[n]).filter(Boolean))].map((value) => {
              const on = v.options[n] === value, stocked = p.variants.some((x) => x.options[n] === value && x.stock > 0);
              return <button key={value} type="button" aria-pressed={on} onClick={() => choose(n, value)} className={cn("min-h-11 rounded-md border px-4 font-semibold transition", on ? "border-brand bg-brand text-brand-ink" : "border-line hover:border-ink", !stocked && !on && "text-muted line-through")}>{value}</button>;
            })}
          </div>
        </fieldset>
      ))}

      <p className={cn("mt-5 flex items-center gap-2 font-semibold", ok ? (stock <= 5 ? "text-warn" : "text-ok") : "text-bad")}>
        <CircleCheck className="size-5" aria-hidden />{ok ? (stock <= 5 ? `Only ${stock} left` : `${t("inStock")}, ${stock.toLocaleString("en-IN")} available`) : t("outOfStock")}
      </p>

      <div ref={anchor}>
        {ok ? (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap items-center gap-4"><Qty value={qty} min={v.min_qty} max={max} onChange={setQty} label={p.name} />{qty > 1 && <span className="num text-muted">{inr(unit * qty)} for {qty}</span>}{v.min_qty > 1 && <span className="text-sm text-muted">Minimum {v.min_qty}</span>}</div>
            <div className="flex flex-col gap-3 min-[420px]:flex-row">{buttons()}</div>
          </div>
        ) : <BackInStock variantId={v.id} />}
      </div>

      {!compact && v.tiers.length > 0 && (
        <div className="mt-6">
          <h2 className="mb-2 text-sm font-semibold tracking-normal">Buy more, pay less for each</h2>
          <ul className="flex flex-wrap gap-2">{[{ min_qty: v.min_qty, unit_price: v.price }, ...v.tiers].map((tier, i, all) => { const on = qty >= tier.min_qty && (!all[i + 1] || qty < all[i + 1].min_qty); return <li key={tier.min_qty}><button type="button" disabled={tier.min_qty > max} onClick={() => setQty(tier.min_qty)} className={cn("num rounded-md border px-3 py-2 text-left text-sm transition disabled:opacity-40", on ? "border-brand bg-tile" : "border-line hover:border-ink")}><b className="block text-[length:var(--body)]">{inr(tier.unit_price)}</b>{all[i + 1] ? `${tier.min_qty} to ${all[i + 1].min_qty - 1}` : `${tier.min_qty} or more`}</button></li>; })}</ul>
        </div>
      )}
      {!compact && <div className="-ml-3 mt-3 flex flex-wrap"><WishButton id={p.id} name={p.name} withText /><CompareButton id={p.id} name={p.name} /></div>}
      {!compact && <PinCheck variantId={v.id} qty={qty} />}

      {!compact && ok && (
        <div className={cn("fixed inset-x-0 bottom-0 z-40 border-t bg-bg/95 px-4 pb-[max(.75rem,env(safe-area-inset-bottom))] pt-3 backdrop-blur transition-transform duration-300 lg:hidden", stuck ? "translate-y-0" : "invisible translate-y-full")}>
          <div className="flex items-center gap-3"><span className="num shrink-0 text-lg font-bold">{inr(unit * qty)}</span>{buttons(true)}</div>
        </div>
      )}
    </div>
  );
}

function BackInStock({ variantId }: { variantId: number }) {
  const { me, t } = useShop(), { busy, run, errorFor } = useAction(), [done, setDone] = useState("");
  if (done) return <Notice tone="ok" className="mt-4">{done}</Notice>;
  return (
    <form method="post" className="mt-4 flex items-end gap-2" onSubmit={async (e) => { e.preventDefault(); const email = String(new FormData(e.currentTarget).get("email")); const r = await run(() => api<{ message: string }>("POST", "/stock-alerts", { body: { variant_id: variantId, email } })); if (r) setDone(r.message); }}>
      <Input label="Email me when it is back in stock" name="email" type="email" required autoComplete="email" defaultValue={me?.email} error={errorFor("email")} wrap="flex-1" />
      <Button type="submit" variant="dark" busy={busy}><BellRing className="size-4.5" aria-hidden /><span className="sr-only">{t("notify")}</span></Button>
    </form>
  );
}

export function PinCheck({ variantId, qty = 1, className }: { variantId?: number; qty?: number; className?: string }) {
  const { store } = useShop(), { busy, run, errorFor, error } = useAction(), [pin, setPin] = useState(""), [r, setR] = useState<Delivery | null>(null);
  useEffect(() => { try { const v = localStorage.getItem("pin"); if (v && /^\d{6}$/.test(v)) setPin(v); } catch { /* not available */ } }, []); // eslint-disable-line react-hooks/set-state-in-effect
  const check = async (e: React.FormEvent) => {
    e.preventDefault();
    setR(null);
    const x = await run(() => api<Delivery>("POST", "/shipping/check", { body: { pincode: pin, variant_id: variantId, qty } }), { quiet: true });
    if (x) { setR(x); try { localStorage.setItem("pin", pin); } catch { /* not available */ } }
  };
  return (
    <div className={cn("mt-6 border-t pt-5", className)}>
      <form method="post" onSubmit={check} className="flex items-end gap-2">
        <Input label="Check delivery to your PIN code" name="pincode" inputMode="numeric" autoComplete="postal-code" pattern="[1-9][0-9]{5}" maxLength={6} required placeholder="6 digits" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))} wrap="w-full max-w-60" />
        <Button type="submit" variant="soft" busy={busy}>Check</Button>
      </form>
      <div aria-live="polite" className="mt-3 space-y-2">
        {error && <Notice tone="bad">{errorFor("pincode") ?? error.message}</Notice>}
        {r && !r.serviceable && <Notice tone="warn">{r.message}</Notice>}
        {r?.serviceable && (
          <div className="space-y-2">
            <p className="flex items-center gap-2 text-muted"><MapPin className="size-4.5" aria-hidden />Delivers to {r.pincode}{r.states?.length ? `, ${r.states.join(" or ")}` : ""}</p>
            {r.methods.map((m) => <p key={m.code} className="flex items-center gap-2"><Truck className="size-4.5 text-link" aria-hidden /><span><b>{m.name}</b>, <span className="num">{inr(m.price)}</span>{m.eta_text && `, arrives by ${m.eta_text}`}</span></p>)}
            {store.checkout.free_shipping_above > 0 && <p className="text-sm text-muted">Free on orders above {inr(store.checkout.free_shipping_above)}.</p>}
            <p className="text-sm text-muted">{r.cod_available ? "Cash on delivery is available." : "Cash on delivery is not available for this item and PIN code."}{!r.methods.some((m) => m.eta_text) && " The courier gives a delivery date once the parcel is booked."}</p>
            {r.notice && <p className="text-sm text-muted">{r.notice}</p>}
          </div>
        )}
      </div>
    </div>
  );
}
export const stockWords = (n: number) => (n > 0 ? plural(n, "in stock", "in stock") : "Out of stock");
