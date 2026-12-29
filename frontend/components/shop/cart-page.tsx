"use client";
import { ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Crumbs, Empty, Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { AnimatePresence } from "@/components/ui/motion";
import { api } from "@/lib/api";
import { inr } from "@/lib/format";
import type { Card, Cart, Product } from "@/lib/types";
import { Picture } from "./bits";
import { PinCheck } from "./buy-box";
import { CartRow, FreeDelivery, useLine } from "./cart-sheet";
import { useShop } from "./provider";
import { Shelf } from "./shelf";
import { Coupon, TotalsList } from "./totals";
import { Robot } from "@/components/shop/robot";

export function CartPage() {
  const { cart, t } = useShop(), ops = useLine();
  if (!cart) return <div className="wrap py-10"><Skeleton className="h-10 w-48" /><Skeleton className="mt-8 h-72" /></div>;
  const saved = cart.saved.length > 0 && (
    <section className="mt-12" aria-labelledby="later"><h2 id="later" className="text-xl">Saved for later</h2>
      <ul className="mt-4 grid gap-4 sm:grid-cols-2">{cart.saved.map((l) => <li key={l.id} className="panel flex items-center gap-4 p-3"><Picture image={l.image} alt="" art={l.art} className="size-18 shrink-0" sizes="72px" /><div className="min-w-0 flex-1"><Link href={`/products/${l.slug}`} className="line-clamp-2 font-semibold hover:text-link">{l.name}</Link><p className="num text-sm text-muted">{inr(l.unit_price)}</p><div className="mt-1 flex gap-4"><button type="button" className="link min-h-9 text-sm" onClick={() => ops.save(l.id, false)}>Move to cart</button><button type="button" className="min-h-9 text-sm font-semibold text-muted hover:text-bad" onClick={() => ops.remove(l.id)}>Remove<span className="sr-only"> {l.name}</span></button></div></div></li>)}</ul>
    </section>
  );
  return (
    <div className="wrap pb-10">
      <Crumbs items={[{ name: t("cart") }]} />
      <h1 className="text-3xl sm:text-4xl">Your cart</h1>
      {cart.items.length === 0 ? <><Empty title={t("emptyCart")} art={<Robot pose="cart" stand="robot" />} action={<><Button asChild><Link href="/products">Browse parts</Link></Button><Button asChild variant="outline"><Link href="/projects">Start from a project</Link></Button></>}>Search for a part, or start from a project and get the whole list.</Empty>{saved}</> : (
        <div className="mt-5 grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:gap-8">
          <div><FreeDelivery cart={cart} /><ul className="panel mt-4 divide-y px-4 sm:px-6"><AnimatePresence initial={false}>{cart.items.map((l) => <CartRow key={l.id} l={l} ops={ops} roomy />)}</AnimatePresence></ul>{saved}</div>
          <aside className="panel p-5 sm:p-6 lg:sticky lg:top-36" aria-label="Order summary"><h2 className="mb-4 text-xl">Order summary</h2>
            <Coupon />
            {cart.totals && <div className="mt-4"><TotalsList t={cart.totals} delivery="later" /></div>}
            {!cart.can_checkout && <Notice tone="warn" className="mt-4">Fix the items marked in red to continue.</Notice>}
            {cart.can_checkout ? <Button asChild size="lg" block className="mt-5"><Link href="/checkout">{t("checkout")}</Link></Button> : <Button size="lg" block className="mt-5" disabled>{t("checkout")}</Button>}
            <p className="mt-3 flex items-center justify-center gap-2 text-sm text-muted"><ShieldCheck className="size-4" aria-hidden />Payment is handled by Razorpay. We never see your card.</p>
            <PinCheck className="mt-5" />
          </aside>
        </div>
      )}
      <GoesWith cart={cart} />
    </div>
  );
}

/** Accessories of what is in the cart, minus what is already there. */
function GoesWith({ cart }: { cart: Cart }) {
  const [cards, setCards] = useState<Card[]>([]), slugs = [...new Set(cart.items.map((l) => l.slug))].slice(0, 3).join(",");
  useEffect(() => {
    if (!slugs) return;
    let live = true;
    Promise.all(slugs.split(",").map((s) => api<Product>("GET", `/products/${s}`).then((p) => [...p.accessories, ...p.bought_together]).catch(() => []))).then((r) => { if (live) setCards([...new Map(r.flat().filter((c) => c.in_stock).map((c) => [c.id, c])).values()].slice(0, 10)); });
    return () => { live = false; };
  }, [slugs]);
  const mine = new Set(cart.items.map((l) => l.slug)), rest = cards.filter((c) => !mine.has(c.slug));
  return cart.items.length > 0 && rest.length > 1 ? <div className="-mx-4 mt-6"><Shelf title="Goes well with your parts" items={rest} /></div> : null;
}
