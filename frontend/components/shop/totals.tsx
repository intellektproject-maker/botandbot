"use client";
import { Tag, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { Rupees } from "@/components/ui/number";
import { api } from "@/lib/api";
import { cn, inr, pct } from "@/lib/format";
import type { Cart, Totals } from "@/lib/types";
import { useAction, useShop } from "./provider";

export function TotalsList({ t, delivery }: { t: Totals; delivery?: "known" | "later" }) {
  const b = t.tax_breakup, line = (name: React.ReactNode, v: React.ReactNode, tone?: string) => <div className={cn("flex justify-between gap-4 py-1", tone)}><dt>{name}</dt><dd className="num font-semibold">{v}</dd></div>;
  return (
    <dl>
      {line("Items", inr(t.items_total))}
      {Number(t.coupon_discount) > 0 && line(`Coupon ${t.coupon_code}`, `−${inr(t.coupon_discount)}`, "text-ok")}
      {Number(t.points_discount) > 0 && line(`${t.points} reward points`, `−${inr(t.points_discount)}`, "text-ok")}
      {delivery === "known" ? line("Delivery", Number(t.shipping) === 0 ? <>{Number(t.shipping_before_offer) > 0 && <s className="mr-2 font-normal text-muted">{inr(t.shipping_before_offer)}</s>}<span className="text-ok">Free</span></> : inr(t.shipping)) : line("Delivery", <span className="font-normal text-muted">At checkout</span>)}
      {Number(t.cod_fee) > 0 && line("Cash on delivery fee", inr(t.cod_fee))}
      <div className="mt-2 flex items-baseline justify-between border-t pt-3"><dt className="font-bold">Total</dt><dd className="text-2xl font-bold"><Rupees value={t.grand_total} /></dd></div>
      <div className="mt-1 text-sm text-muted">
        <details><summary className="link min-h-[24px]">Includes {inr(t.tax)} GST</summary>
          <div className="mt-1 space-y-0.5">{b.interstate ? <p className="num flex justify-between"><span>IGST</span><span>{inr(b.igst)}</span></p> : <><p className="num flex justify-between"><span>CGST</span><span>{inr(b.cgst)}</span></p><p className="num flex justify-between"><span>{b.sgst_label}</span><span>{inr(b.sgst)}</span></p></>}{b.rates.map((r) => <p key={r.rate} className="num flex justify-between"><span>{pct(r.rate)}% on {inr(r.taxable)}</span><span>{inr(r.tax)}</span></p>)}</div></details>
        {Number(t.savings) > 0 && <p className="mt-1 text-ok">You save {inr(t.savings)} on regular prices</p>}
      </div>
    </dl>
  );
}

export function Coupon({ onChange }: { onChange?: () => void }) {
  const { cart, setCart } = useShop(), { busy, run, error } = useAction(), [open, setOpen] = useState(false);
  if (cart?.coupon_code) return (
    <div className={cn("flex items-center justify-between rounded-md px-3 py-2", cart.coupon_error ? "bg-warn-bg text-warn" : "bg-ok-bg text-ok")}><span className="flex items-center gap-2 font-semibold"><Tag className="size-4" aria-hidden />{cart.coupon_error ? `${cart.coupon_code}: ${cart.coupon_error}` : `${cart.coupon_code} applied`}</span><button type="button" disabled={busy} aria-label="Remove coupon" className="grid size-9 place-items-center rounded-full hover:bg-bg/50" onClick={async () => { const c = await run(() => api<Cart>("DELETE", "/cart/coupon")); if (c) { setCart(c); onChange?.(); } }}><X className="size-4" /></button></div>
  );
  if (!open) return <button type="button" onClick={() => setOpen(true)} className="link inline-flex min-h-9 items-center gap-2"><Tag className="size-4" aria-hidden />Add a coupon code</button>;
  return <form method="post" className="flex items-end gap-2" onSubmit={async (e) => { e.preventDefault(); const code = String(new FormData(e.currentTarget).get("code")); const c = await run(() => api<Cart>("PUT", "/cart/coupon", { body: { code } }), { quiet: true }); if (c) { setCart(c); setOpen(false); onChange?.(); } }}><Input label="Coupon code" name="code" required autoFocus autoCapitalize="characters" className="uppercase" maxLength={40} error={error?.message} wrap="flex-1" /><Button type="submit" variant="soft" busy={busy} className={cn(error && "mb-7")}>Apply</Button></form>;
}
