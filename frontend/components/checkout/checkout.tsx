"use client";
import { Banknote, Check as Tick, CreditCard, Lock, Pencil, ReceiptIndianRupee, ShieldCheck, Truck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { ProductArt } from "@/components/art";
import { Picture } from "@/components/shop/bits";
import { useAction, useShop } from "@/components/shop/provider";
import { Coupon, TotalsList } from "@/components/shop/totals";
import { Badge, Empty, Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Input } from "@/components/ui/field";
import { api, ApiFail, message } from "@/lib/api";
import { cn, inr, plural } from "@/lib/format";
import type { Address, Cart, Delivery, Placed, Totals } from "@/lib/types";
import { AddressFields, AddressLines, blank, complete, local } from "./address-form";
import { orderToken, pay } from "./pay";
import { TrackLine } from "./track-line";
import { Robot } from "@/components/shop/robot";

type Quote = { totals: Totals; shipping: Delivery };
const STEPS = ["Address", "Delivery", "Payment"];

export function Checkout() {
  const { cart, setCart, me, store } = useShop(), router = useRouter(), { busy, run, error, setError, errorFor } = useAction();
  const [step, setStep] = useState(0), [email, setEmail] = useState(""), [ship, setShip] = useState<Address>(blank), [bill, setBill] = useState<Address>(blank), [same, setSame] = useState(true), [biz, setBiz] = useState(false), [company, setCompany] = useState(""), [gstin, setGstin] = useState("");
  const [saved, setSaved] = useState<Address[]>([]), [pick, setPick] = useState<number | "new">("new"), [keep, setKeep] = useState(true), [method, setMethod] = useState<string | null>(null), [payBy, setPayBy] = useState<"razorpay" | "cod">("razorpay"), [points, setPoints] = useState(0), [note, setNote] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null), [placing, setPlacing] = useState(false), [agree, setAgree] = useState(false), [missed, setMissed] = useState(false), key = useRef(""), top = useRef<HTMLDivElement>(null);
  const mail = me?.email ?? email;

  useEffect(() => {
    if (!me) return;
    api<Address[]>("GET", "/addresses").then((a) => { setSaved(a); if (a[0]) { setPick(a[0].id!); setShip({ ...blank, ...a[0], phone: local(a[0].phone) }); } else setShip((s) => (s.name ? s : { ...s, name: me.name, phone: local(me.phone ?? "") })); }).catch(() => {});
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (me.gstin) { setBiz(true); setGstin(me.gstin); setCompany(me.company_name); }
  }, [me]);

  const refresh = useCallback(async (o: { method?: string | null; pay?: "razorpay" | "cod"; points?: number } = {}) => {
    const q = await run(() => api<Quote>("POST", "/checkout/quote", { body: { pincode: ship.pincode, state_code: ship.state_code, email: mail || null, shipping_method: o.method === undefined ? method : o.method, payment_method: o.pay ?? payBy, points: o.points ?? points } }), { quiet: true });
    if (q) { setQuote(q); if (q.shipping.selected) setMethod(q.shipping.selected); }
    return q;
  }, [run, ship.pincode, ship.state_code, mail, method, payBy, points]);

  if (!cart || me === undefined) return <div className="wrap max-w-6xl py-10"><Skeleton className="h-16" /><Skeleton className="mt-8 h-96" /></div>;
  if (!cart.items.length && !placing) return <Empty as="h1" title="Your cart is empty" art={<Robot pose="cart" stand="robot" />} action={<Button asChild><Link href="/products">Browse parts</Link></Button>} />;
  if (!me && !store.checkout.guest_checkout) return <Empty as="h1" title="Sign in to check out" art={<span className="block size-36"><ProductArt name="rfid" /></span>} action={<><Button asChild><Link href="/login?next=/checkout">Sign in</Link></Button><Button asChild variant="outline"><Link href="/register?next=/checkout">Create an account</Link></Button></>} />;

  const go = (n: number) => { setStep(n); setError(null); requestAnimationFrame(() => { top.current?.scrollIntoView({ block: "start" }); top.current?.querySelector<HTMLElement>(`[data-step="${n}"] h2`)?.focus(); }); };
  const toDelivery = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = await refresh({ method: null });
    if (q?.shipping.serviceable) go(1);
  };
  const choosePay = async (p: "razorpay" | "cod") => { setPayBy(p); await refresh({ pay: p }); };
  const place = async () => {
    if (!agree) { setMissed(true); return; }
    if (!quote) return;
    setPlacing(true); setError(null);
    key.current ||= crypto.randomUUID();
    try {
      const o = await api<Placed>("POST", "/checkout", { headers: { "Idempotency-Key": key.current }, body: { accept_terms: agree, email: mail, shipping_address: clean(ship), billing_address: same ? null : clean(bill), company_name: biz ? company : "", gstin: biz ? gstin : "", shipping_method: method, payment_method: payBy, points, note, save_address: !!me && pick === "new" && keep, expected_total: quote.totals.grand_total } });
      orderToken.set(o.order_number, o.access_token);
      let result = "";
      if (o.payment) { try { result = await pay(o.payment, { name: store.branding.name, color: store.branding.color_primary }); } catch (e) { toast.error(message(e)); result = "closed"; } }
      api<Cart>("GET", "/cart").then(setCart).catch(() => {});
      router.push(`/order/${o.order_number}${result ? `?result=${result}` : "?result=placed"}`);
    } catch (e) {
      key.current = ""; setPlacing(false);
      const f = e instanceof ApiFail ? e : new ApiFail(0, "error", message(e));
      if (f.code === "total_changed" || f.code === "price_changed" || f.status === 409) { api<Cart>("GET", "/cart").then(setCart).catch(() => {}); await refresh(); }
      setError(f);
      if (/address|email|gstin/.test(f.field ?? "")) setStep(0);
    }
  };
  const s = quote?.shipping, cod = s?.payment_methods?.find((m) => m.code === "cod"), online = s?.payment_methods?.find((m) => m.code === "razorpay");
  const card = (n: number) => cn("panel p-5 transition-[border-color,box-shadow] duration-300 sm:p-7", step === n ? "border-ink/20 shadow-card" : step < n && "bg-surface");
  const head = (n: number, title: string) => <div className="flex items-center gap-3"><span aria-hidden className={cn("num grid size-8 shrink-0 place-items-center rounded-full text-sm font-semibold", step > n ? "bg-ok text-bg" : step === n ? "bg-brand text-white" : "border bg-bg text-muted")}>{step > n ? <Tick className="size-4" strokeWidth={3} /> : n + 1}</span><h2 tabIndex={-1} className={cn("flex-1 text-xl outline-none", step < n && "text-muted")}>{title}</h2>{step > n && <button type="button" onClick={() => go(n)} className="link inline-flex min-h-9 items-center gap-1.5"><Pencil className="size-4" aria-hidden />Change<span className="sr-only"> {title.toLowerCase()}</span></button>}</div>;
  const option = "flex cursor-pointer items-start gap-3 rounded-lg border p-4 transition hover:border-ink/40 has-checked:border-brand has-checked:bg-tile has-checked:ring-1 has-checked:ring-brand has-disabled:cursor-not-allowed has-disabled:opacity-60";
  return (
    <div className="wrap max-w-6xl pb-10 pt-6" ref={top}>
      <h1 className="sr-only">Checkout</h1>
      <div className="mx-auto max-w-2xl"><TrackLine steps={STEPS} at={placing ? 2 : step} /></div>
      <div className="mt-8 grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:gap-8">
        <div className="space-y-4">
          <section data-step="0" className={card(0)}>
            {head(0, "Where should it go?")}
            {step === 0 ? (
              <form method="post" onSubmit={toDelivery} className="mt-6 animate-fade space-y-6">
                {me ? <p className="text-muted">Signed in as {me.email}</p> : <div><Input label="Email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={errorFor("email")} hint="Your confirmation and invoice go here." /><p className="mt-2 text-sm text-muted">Have an account? <Link href="/login?next=/checkout" className="link">Sign in</Link> to use saved addresses and points.</p></div>}
                {saved.length > 0 && (
                  <fieldset><legend className="sr-only">Saved addresses</legend><div className="grid gap-3 sm:grid-cols-2">
                    {saved.map((a) => <label key={a.id} className={option}><input type="radio" name="address" checked={pick === a.id} onChange={() => { setPick(a.id!); setShip({ ...blank, ...a, phone: local(a.phone) }); }} className="mt-1 size-4.5 accent-[var(--brand)]" /><span><Badge className="mb-1">{a.label}</Badge><AddressLines a={a} /></span></label>)}
                    <label className={option}><input type="radio" name="address" checked={pick === "new"} onChange={() => { setPick("new"); setShip({ ...blank, name: me?.name ?? "" }); }} className="mt-1 size-4.5 accent-[var(--brand)]" /><b>Use a new address</b></label>
                  </div></fieldset>
                )}
                {pick === "new" && <><AddressFields value={ship} onChange={setShip} errorFor={errorFor} />{me && <Check label="Save this address for next time" checked={keep} onChange={(e) => setKeep(e.target.checked)} />}</>}
                <div className="space-y-2 border-t pt-4">
                  <Check label="Bill to the same address" checked={same} onChange={(e) => { setSame(e.target.checked); if (!bill.name) setBill({ ...blank, name: ship.name, phone: ship.phone }); }} />
                  {!same && <div className="rounded-lg bg-surface p-4"><h3 className="mb-4 text-base">Billing address</h3><AddressFields value={bill} onChange={setBill} errorFor={errorFor} group="billing" /></div>}
                  <Check label="I need a GST invoice for a business or school" checked={biz} onChange={(e) => setBiz(e.target.checked)} />
                  {biz && <div className="grid gap-4 rounded-lg bg-surface p-4 sm:grid-cols-2"><Input label="Company or institution" required value={company} onChange={(e) => setCompany(e.target.value)} autoComplete="organization" maxLength={160} /><Input label="GSTIN" value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase().replace(/\s/g, ""))} maxLength={15} className="font-mono" error={errorFor("gstin")} hint="15 characters. Leave empty if you don't have one." /></div>}
                </div>
                {error && !error.field && <Notice tone="bad">{error.message}</Notice>}
                {s && !s.serviceable && <Notice tone="warn">{s.message}</Notice>}
                <Button type="submit" size="lg" busy={busy} disabled={!complete(ship) || (!same && !complete(bill))} className="w-full sm:w-auto">Continue to delivery</Button>
              </form>
            ) : <div className="mt-3 pl-11 text-muted"><p>{mail}</p><AddressLines a={ship} />{biz && gstin && <p className="font-mono text-sm">{gstin}</p>}</div>}
          </section>

          <section data-step="1" className={card(1)}>
            {head(1, "How should it arrive?")}
            {step === 1 && s && (
              <div className="mt-6 animate-rise space-y-4">
                <fieldset className="space-y-3"><legend className="sr-only">Delivery method</legend>{s.methods.map((m) => <label key={m.code} className={option}><input type="radio" name="method" checked={method === m.code} onChange={() => { setMethod(m.code); void refresh({ method: m.code }); }} className="mt-1 size-4.5 accent-[var(--brand)]" /><Truck className="mt-0.5 size-5 text-link" aria-hidden /><span className="flex-1"><b className="block">{m.name}</b><span className="text-sm text-muted">{m.eta_text ? `Arrives by ${m.eta_text}, according to the courier` : "We send the courier's delivery date once your parcel is booked"}</span></span><b className="num">{Number(quote.totals.shipping) === 0 && method === m.code ? "Free" : inr(m.price)}</b></label>)}</fieldset>
                {s.notice && <Notice>{s.notice}</Notice>}
                {error && <Notice tone="bad">{error.message}</Notice>}
                <Button size="lg" busy={busy} disabled={!method} onClick={() => go(2)} className="w-full sm:w-auto">Continue to payment</Button>
              </div>
            )}
            {step > 1 && s && <p className="mt-3 pl-11 text-muted">{s.methods.find((m) => m.code === method)?.name}</p>}
          </section>

          <section data-step="2" className={card(2)}>
            {head(2, "How will you pay?")}
            {step === 2 && s && quote && (
              <div className="mt-6 animate-rise space-y-5">
                <fieldset className="space-y-3"><legend className="sr-only">Payment method</legend>
                  <label className={option}><input type="radio" name="pay" checked={payBy === "razorpay"} disabled={!online} onChange={() => choosePay("razorpay")} className="mt-1 size-4.5 accent-[var(--brand)]" /><CreditCard className="mt-0.5 size-5 text-link" aria-hidden /><span className="flex-1"><b className="block">UPI, card, net banking or wallet</b><span className="text-sm text-muted">{online ? "You pay in Razorpay's secure window. We never see or store card details." : "Online payment is not available right now."}</span>{online && online.mode !== "live" && <Badge tone="warn" className="mt-2 whitespace-normal">Test mode. No real money is taken.</Badge>}</span></label>
                  <label className={option}><input type="radio" name="pay" checked={payBy === "cod"} disabled={!cod} onChange={() => choosePay("cod")} className="mt-1 size-4.5 accent-[var(--brand)]" /><Banknote className="mt-0.5 size-5 text-link" aria-hidden /><span className="flex-1"><b className="block">Cash on delivery</b><span className="text-sm text-muted">{cod ? "Pay the courier when your parcel arrives." : "Not available for this order, address or product."}</span></span>{cod?.fee && Number(cod.fee) > 0 && <span className="num text-sm">+{inr(cod.fee)}</span>}</label>
                </fieldset>
                {cart.points && cart.points.max_usable > 0 && <Check label={`Use ${plural(cart.points.max_usable, "reward point")}`} hint={`You have ${cart.points.balance}. Worth ${inr(cart.points.max_usable * Number(store.loyalty.point_value))} on this order.`} checked={points > 0} onChange={(e) => { const n = e.target.checked ? cart.points!.max_usable : 0; setPoints(n); void refresh({ points: n }); }} />}
                <Input label="Note for us" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="Anything we should know about this order" />
                {error && <Notice tone="bad">{error.message}</Notice>}
                <Check checked={agree} onChange={(e) => { setAgree(e.target.checked); setMissed(false); }} aria-invalid={missed || undefined} label={<>I agree to the <Link href="/terms-and-conditions" target="_blank" className="link">terms</Link>, the <Link href="/cancellation-refund-policy" target="_blank" className="link">return policy</Link> and the <Link href="/privacy-policy" target="_blank" className="link">privacy policy</Link>.</>} />
                {missed && <p role="alert" className="text-sm font-medium text-bad">Please tick this box to place your order.</p>}
                <Button size="lg" block busy={placing || busy} disabled={payBy === "razorpay" ? !online : !cod} onClick={place}><Lock className="size-4.5" aria-hidden />{payBy === "cod" ? `Place order for ${inr(quote.totals.grand_total)}` : `Pay ${inr(quote.totals.grand_total)}`}</Button>
                
              </div>
            )}
          </section>
        </div>

        <aside aria-label="Order summary" className="panel p-5 sm:p-6 lg:sticky lg:top-24">
          <div className="flex items-baseline justify-between"><h2 className="text-lg">{plural(cart.count, "item")}</h2><Link href="/cart" className="link text-sm">Edit cart</Link></div>
          <ul className="my-4 max-h-72 space-y-3 overflow-y-auto">{cart.items.map((l) => <li key={l.id} className="flex items-center gap-3"><Picture image={l.image} alt="" art={l.art} className="size-13 shrink-0" sizes="52px" /><span className="min-w-0 flex-1 text-sm"><span className="line-clamp-2 font-semibold">{l.name}</span><span className="num text-muted">Quantity {l.qty}</span>{l.problem && <span className="block font-semibold text-bad">{l.problem}</span>}</span><b className="num text-sm">{inr(l.line_total)}</b></li>)}</ul>
          <div className="border-t pt-4"><Coupon onChange={() => { if (step > 0) void refresh(); }} /></div>
          <div className={cn("mt-3 transition-opacity", busy && "opacity-50")} aria-live="polite">{(quote?.totals ?? cart.totals) && <TotalsList t={(step > 0 && quote ? quote.totals : cart.totals)!} delivery={step > 0 && quote ? "known" : "later"} />}</div>
          <ul className="mt-5 space-y-2 border-t pt-4 text-sm text-muted"><li className="flex items-center gap-2.5"><ShieldCheck className="size-4.5" aria-hidden />Your card details go only to Razorpay</li><li className="flex items-center gap-2.5"><ReceiptIndianRupee className="size-4.5" aria-hidden />GST invoice by email with every order</li></ul>
        </aside>
      </div>
    </div>
  );
}
const clean = (a: Address) => ({ name: a.name, phone: a.phone, line1: a.line1, line2: a.line2, city: a.city, state_code: a.state_code, pincode: a.pincode });
