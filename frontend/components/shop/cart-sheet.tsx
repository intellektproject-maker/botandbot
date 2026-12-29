"use client";
import { Bookmark, Trash2, Truck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Empty, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { AnimatePresence, m } from "@/components/ui/motion";
import { Rupees } from "@/components/ui/number";
import { Overlay } from "@/components/ui/overlay";
import { api, message } from "@/lib/api";
import { cn, inr } from "@/lib/format";
import type { Cart, CartLine } from "@/lib/types";
import { Picture, Qty } from "./bits";
import { useShop } from "./provider";
import { Robot } from "@/components/shop/robot";

/** How far the cart is from free delivery. */
export function FreeDelivery({ cart }: { cart: Cart }) {
  const goal = Number(cart.free_shipping_above), now = Number(cart.totals?.items_total ?? 0) - Number(cart.totals?.coupon_discount ?? 0);
  if (!goal || !cart.totals) return null;
  const share = Math.min(1, now / goal), left = goal - now;
  return (
    <div className="rounded-md bg-surface px-4 py-3">
      <p className="flex items-center gap-2.5 text-sm font-medium" aria-live="polite"><Truck className={cn("size-4.5 shrink-0", left > 0 ? "text-link" : "text-ok")} aria-hidden />{left > 0 ? <span>Add <b className="num">{inr(left)}</b> more for free delivery</span> : "Delivery is free on this order"}</p>
      <div className="track mt-2.5"><i style={{ width: `${share * 100}%`, background: left > 0 ? undefined : "var(--ok)" }} /></div>
    </div>
  );
}

export function useLine() {
  const { setCart } = useShop(), [busy, setBusy] = useState<number | null>(null);
  const run = async (id: number, fn: () => Promise<Cart>) => { setBusy(id); try { setCart(await fn()); } catch (e) { toast.error(message(e)); } finally { setBusy(null); } };
  return {
    busy,
    qty: (id: number, qty: number) => run(id, () => api<Cart>("PATCH", `/cart/items/${id}`, { body: { qty } })),
    save: (id: number, on: boolean) => run(id, () => api<Cart>("PATCH", `/cart/items/${id}`, { body: { saved_for_later: on } })),
    remove: (id: number) => run(id, () => api<Cart>("DELETE", `/cart/items/${id}`)),
  };
}

export function CartRow({ l, ops, roomy }: { l: CartLine; ops: ReturnType<typeof useLine>; roomy?: boolean }) {
  const off = ops.busy === l.id, icon = "grid size-9 place-items-center rounded-md text-muted transition hover:bg-tile hover:text-ink";
  return (
    <m.li layout="position" initial={{ opacity: 0, height: 0 }} animate={{ opacity: off ? 0.5 : 1, height: "auto" }} exit={{ opacity: 0, height: 0, x: 24 }} className="overflow-hidden"><div className="flex gap-4 py-4">
      <Link href={`/products/${l.slug}`} tabIndex={-1} aria-hidden><Picture image={l.image} alt="" art={l.art} className={roomy ? "size-24 sm:size-28" : "size-18"} sizes="112px" /></Link>
      <div className="min-w-0 flex-1">
        <div className="flex justify-between gap-3"><Link href={`/products/${l.slug}`} className="line-clamp-2 font-semibold hover:text-link">{l.name}</Link><b className="shrink-0"><Rupees value={l.line_total} /></b></div>
        <p className="num text-sm text-muted">{inr(l.unit_price)} each{Number(l.regular_price) > Number(l.unit_price) && <>, <s>{inr(l.regular_price)}</s></>}</p>
        {l.parts.length > 0 && <details className="mt-1 text-sm text-muted"><summary className="link">{l.parts.length} parts in this kit</summary><ul className="mt-1 space-y-0.5">{l.parts.map((x) => <li key={x.name}>{x.qty} × {x.name}</li>)}</ul></details>}
        {l.problem && <Badge tone="bad" className="mt-1.5 whitespace-normal">{l.problem}</Badge>}
        <div className="mt-2 flex items-center gap-1"><Qty small value={l.qty} min={l.min_qty} max={Math.max(l.min_qty, l.max_qty)} disabled={off} onChange={(q) => ops.qty(l.id, q)} label={l.name} /><button type="button" className={cn(icon, "ml-2")} disabled={off} onClick={() => ops.save(l.id, true)} aria-label={`Save ${l.name} for later`} title="Save for later"><Bookmark className="size-4.5" /></button><button type="button" className={icon} disabled={off} onClick={() => ops.remove(l.id)} aria-label={`Remove ${l.name}`} title="Remove"><Trash2 className="size-4.5" /></button></div>
      </div></div>
    </m.li>
  );
}

export function CartSheet() {
  const { cart, cartOpen, setCartOpen, t } = useShop(), ops = useLine(), close = () => setCartOpen(false);
  return (
    <Overlay open={cartOpen} onOpenChange={setCartOpen} title={`${t("cart")}${cart?.count ? ` (${cart.count})` : ""}`} side="right">
      {!cart || cart.items.length === 0 ? (
        <Empty title={t("emptyCart")} art={<Robot pose="cart" stand="robot" />} action={<><Button asChild><Link href="/products" onClick={close}>Browse parts</Link></Button><Button asChild variant="outline"><Link href="/projects" onClick={close}>Start from a project</Link></Button></>}>Search for a part, or start from a project and get the whole list.</Empty>
      ) : (
        <div className="flex min-h-full flex-col">
          <FreeDelivery cart={cart} />
          <ul className="mt-2 flex-1 divide-y"><AnimatePresence initial={false}>{cart.items.map((l) => <CartRow key={l.id} l={l} ops={ops} />)}</AnimatePresence></ul>
          <div className="sticky -bottom-5 -mx-5 -mb-5 border-t bg-bg px-5 pb-5 pt-4">
            {!cart.can_checkout && <Notice tone="warn" className="mb-3">Fix the items marked above to continue.</Notice>}
            <div className="flex items-baseline justify-between"><span className="text-muted">Total, before delivery</span><b className="text-xl"><Rupees value={cart.totals?.grand_total ?? 0} /></b></div>
            <div className="mt-3 grid grid-cols-2 gap-3"><Button asChild variant="outline"><Link href="/cart" onClick={close}>View cart</Link></Button>{cart.can_checkout ? <Button asChild><Link href="/checkout" onClick={close}>{t("checkout")}</Link></Button> : <Button disabled>{t("checkout")}</Button>}</div>
          </div>
        </div>
      )}
    </Overlay>
  );
}
