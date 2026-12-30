"use client";
import { CircleX, ClipboardCheck, Clock3, ExternalLink, FileDown, House, MapPin, Package, PackageCheck, RotateCcw, Truck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { ProductArt } from "@/components/art";
import { Picture } from "@/components/shop/bits";
import { Robot } from "@/components/shop/robot";
import { useAction, useShop } from "@/components/shop/provider";
import { Badge, Empty, Notice, Skeleton, type Tone } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Textarea } from "@/components/ui/field";
import { m } from "@/components/ui/motion";
import { Overlay } from "@/components/ui/overlay";
import { api, ApiFail, download, message } from "@/lib/api";
import { cn, dayTime, inr, pct, plural, titleCase } from "@/lib/format";
import type { Order, PaymentStart, ShipmentView, TimelineEntry } from "@/lib/types";
import { AddressLines } from "./address-form";
import { pay, tokenHeader } from "./pay";
import { TrackLine } from "./track-line";

const STEPS = ["Confirmed", "Packed", "Shipped", "Out for delivery", "Delivered"];
const ICONS = [ClipboardCheck, Package, Truck, MapPin, House];
const AT: Record<string, number> = { pending_payment: -1, payment_failed: -1, confirmed: 0, processing: 0, packed: 1, ready: 1, shipped: 2, in_transit: 2, out_for_delivery: 3, delivered: 4, return_requested: 4, return_approved: 4, returned: 4 };
export const orderTone = (s: string): Tone => (["cancelled", "payment_failed"].includes(s) ? "bad" : ["pending_payment", "return_requested", "refund_initiated"].includes(s) ? "warn" : s === "delivered" || s === "refunded" ? "ok" : "neutral");

/** The line on its own, for places that show where an order is without its history. */
export const OrderLine = ({ status }: { status: string }) => { const at = AT[status]; return at !== undefined && at >= 0 ? <TrackLine steps={STEPS} icons={ICONS} at={at} done={at === STEPS.length - 1} /> : null; };

export function Progress({ status, timeline, shipments }: { status: string; timeline: TimelineEntry[]; shipments: ShipmentView[] }) {
  const at = AT[status];
  return (
    <div>
      {at !== undefined && at >= 0 && <div className="panel px-2 py-6 sm:px-6 sm:py-8"><OrderLine status={status} /></div>}
      <div className="mt-5 grid grid-cols-[minmax(0,1fr)] items-start gap-5 md:grid-cols-2">
        <section className="panel p-5 sm:p-6"><h2 className="mb-3 text-lg">Order history</h2><ol className="space-y-4 border-l-2 pl-5">{[...timeline].reverse().map((t, i) => <li key={i} className="relative animate-rise" style={{ animationDelay: `${Math.min(i, 8) * 45}ms` }}><span aria-hidden className={cn("absolute -left-[28px] top-1 size-3.5 rounded-full border-[3px] border-bg", i === 0 ? "bg-brand ring-3 ring-brand/20" : "bg-muted/50")} /><b>{t.label}</b>{t.note && <span className="block text-sm text-muted">{t.note}</span>}<time dateTime={t.at} className="block text-sm text-muted">{dayTime(t.at)}</time></li>)}</ol></section>
        {shipments.length > 0 && <section className="panel p-5 sm:p-6"><h2 className="mb-3 text-lg">Parcel</h2>{shipments.map((s, i) => <div key={i} className="border-t py-4 first-of-type:border-0 first-of-type:pt-0 last:pb-0"><p className="flex flex-wrap items-center justify-between gap-2"><b>{s.direction === "return" ? "Return parcel, " : ""}{s.courier || "Courier"}</b><Badge>{titleCase(s.status)}</Badge></p>{s.awb && <p className="mt-1 text-sm text-muted">Tracking number <span className="font-mono text-ink">{s.awb}</span></p>}{/^https:\/\//.test(s.tracking_url) && <a href={s.tracking_url} target="_blank" rel="noreferrer" className="link mt-2 inline-flex min-h-9 items-center gap-2">Track with the courier<ExternalLink className="size-4" aria-hidden /></a>}<ul className="mt-2 space-y-2 text-sm">{s.events.map((e, j) => <li key={j}><b>{e.status}</b>{e.location && `, ${e.location}`}{e.description && e.description !== e.status && <span className="block text-muted">{e.description}</span>}<span className="block text-muted">{dayTime(e.at)}</span></li>)}</ul>{!s.events.length && <p className="mt-2 text-sm text-muted">The courier has not scanned this parcel yet.</p>}</div>)}</section>}
      </div>
    </div>
  );
}

/** The circle and the tick draw themselves once. */
const Tick = () => <svg viewBox="0 0 52 52" className="size-14" fill="none" aria-hidden><m.circle cx="26" cy="26" r="23" stroke="#3ddc97" strokeWidth="3" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.6 }} /><m.path d="M16 27l7 7 14-15" stroke="#3ddc97" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.35, delay: 0.5 }} /></svg>;

function Hero({ o, result, onPay, busy }: { o: Order; result: string | null; onPay: () => void; busy: boolean }) {
  if (o.can_pay) {
    const checking = result === "pending";
    return (
      <div className="rounded-lg bg-warn-bg p-6 text-warn sm:p-8">{checking ? <Clock3 className="size-9" aria-hidden /> : <CircleX className="size-9" aria-hidden />}
        <h1 className="mt-3 text-2xl sm:text-3xl">{checking ? "We are checking your payment" : o.status === "payment_failed" ? "Your payment did not go through" : "This order is waiting for payment"}</h1>
        <p className="mt-2 max-w-xl">{checking ? "Your bank can take a few minutes to confirm. This page updates by itself. Please do not pay twice." : "Nothing has been charged. If money left your account, the bank returns it by itself. We hold your items for a short time so that you can try again."}</p>
        {!checking && <Button className="mt-5" size="lg" variant="dark" busy={busy} onClick={onPay}>Pay {inr(o.grand_total)}</Button>}
      </div>
    );
  }
  if (result && ["confirmed", "processing"].includes(o.status)) return (
    <div className="relative overflow-hidden rounded-lg bg-navy p-6 text-white sm:p-10"><Tick /><h1 className="mt-3 text-3xl sm:text-4xl">Thank you, {o.customer_name.split(" ")[0]}</h1><p className="mt-2 max-w-xl text-white/95">Your order is confirmed. {o.payment_method === "cod" ? `Please keep ${inr(o.grand_total)} ready for the courier. ` : "We have received your payment. "}We sent the details to {o.email}.</p><div className="absolute bottom-0 right-6 hidden lg:block"><Robot pose="parcel" /></div></div>
  );
  return null;
}

export function OrderView({ number, account }: { number: string; account?: boolean }) {
  const { store, me, addMany } = useShop(), router = useRouter(), params = useSearchParams(), result = params.get("result"), { busy, run } = useAction();
  const [o, setO] = useState<Order | null>(null), [missing, setMissing] = useState(""), [sheet, setSheet] = useState<"" | "cancel" | "return">("");
  const load = useCallback(() => api<Order>("GET", `/orders/${number}`, { headers: tokenHeader(number) }).then(setO).catch((e: ApiFail) => setMissing(e.status === 404 ? "404" : e.message)), [number]);
  useEffect(() => { if (me !== undefined) void load(); }, [load, me]);
  const waiting = o?.can_pay && result === "pending";
  useEffect(() => { if (!waiting) return; let n = 0; const id = setInterval(() => { if (++n > 40) clearInterval(id); else void load(); }, 4000); return () => clearInterval(id); }, [waiting, load]);

  if (missing === "404") return <Empty title="We could not open this order" art={<span className="block size-36"><ProductArt name="rfid" /></span>} action={<><Button asChild><Link href={`/track?order=${encodeURIComponent(number)}`}>Track with your email</Link></Button><Button asChild variant="outline"><Link href={`/login?next=/order/${encodeURIComponent(number)}`}>Sign in</Link></Button></>}>For your privacy, full order details open only in the browser you ordered from, or after you sign in.</Empty>;
  if (missing) return <Notice tone="bad">{missing}</Notice>;
  if (!o) return <div className="space-y-5"><Skeleton className="h-40" /><Skeleton className="h-72" /></div>;
  const retry = () => run(async () => {
    const p = await api<PaymentStart>("POST", `/payments/${o.number}/start`, { headers: tokenHeader(o.number) });
    const r = await pay(p, { name: store.branding.name, color: store.branding.color_primary });
    await load();
    router.replace(`${account ? "/account/orders" : "/order"}/${o.number}?result=${r}`, { scroll: false });
  });
  const again = async () => { const items = o.items.filter((i) => i.slug); if (!items.length) return; const cards = await Promise.all(items.map((i) => api<{ variants: { id: number; sku: string }[] }>("GET", `/products/${i.slug}`).then((p) => ({ variant_id: p.variants.find((v) => v.sku === i.sku)?.id, qty: i.qty })).catch(() => ({ variant_id: undefined, qty: 0 })))); await addMany(cards.filter((c): c is { variant_id: number; qty: number } => !!c.variant_id)); };
  const line = (k: string, v: React.ReactNode) => <div className="flex justify-between gap-4 py-1"><dt>{k}</dt><dd className="num font-semibold">{v}</dd></div>;
  return (
    <div className="space-y-8">
      <Hero o={o} result={result} onPay={retry} busy={busy} />
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>{result || o.can_pay ? <h2 className="font-mono text-xl">{o.number}</h2> : <h1 className="font-mono text-2xl">{o.number}</h1>}<p className="mt-1 text-muted">Ordered {dayTime(o.created_at)}</p></div>
        <div className="flex flex-wrap items-center gap-2"><Badge tone={orderTone(o.status)} className="h-9 px-3">{o.status_label}</Badge>
          {o.invoice && <Button size="sm" variant="outline" onClick={() => download(`/orders/${o.number}/invoice`, "invoice.pdf", { headers: tokenHeader(o.number) }).catch((e) => toast.error(message(e)))}><FileDown className="size-4" aria-hidden />Invoice</Button>}
          {!o.can_pay && <Button size="sm" variant="outline" onClick={() => void run(again)}><RotateCcw className="size-4" aria-hidden />Buy again</Button>}
          {o.can_return && <Button size="sm" variant="outline" onClick={() => setSheet("return")}>Return items</Button>}{o.can_cancel && <Button size="sm" variant="danger" onClick={() => setSheet("cancel")}>Cancel order</Button>}
        </div>
      </div>
      {o.cancel_pending && <Notice tone="warn">You asked us to cancel this order. We will confirm by email soon.</Notice>}
      {o.returns.filter((r) => r.kind !== "cancel").map((r) => <Notice key={r.number}><b>Return {r.number}:</b> {titleCase(r.status)}. {r.note}</Notice>)}
      {o.refunds.map((r, i) => <Notice key={i} tone="ok"><PackageCheck className="mr-1 inline size-4" aria-hidden />Refund of {inr(r.amount)}: {titleCase(r.status)}. Banks usually take 5 to 7 working days to show it.</Notice>)}
      {!o.can_pay && <Progress status={o.status} timeline={o.timeline} shipments={o.shipments} />}
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 md:grid-cols-[minmax(0,1fr)_340px]">
        <section className="panel p-5 sm:p-6"><h2 className="mb-2 text-lg">{plural(o.item_count, "item")}</h2><ul className="divide-y">{o.items.map((i) => <li key={i.id} className="flex items-center gap-4 py-3">{i.art && <Picture image={i.image} alt="" art={i.art} className="size-16 shrink-0" sizes="64px" />}<div className="min-w-0 flex-1">{i.slug ? <Link href={`/products/${i.slug}`} className="font-semibold hover:text-link">{i.name}</Link> : <b>{i.name}</b>}<p className="text-sm text-muted"><span className="font-mono">{i.sku}</span>, quantity {i.qty}, {pct(i.gst_rate)}% GST{i.kit_name && <><br />Part of {i.kit_name}</>}</p></div><b className="num">{inr(i.line_total)}</b></li>)}</ul></section>
        <aside className="panel space-y-5 p-5 sm:p-6">
          <dl>{line("Items", inr(o.items_total))}{Number(o.coupon_discount) > 0 && line(`Coupon ${o.coupon_code}`, `−${inr(o.coupon_discount)}`)}{Number(o.points_discount) > 0 && line("Reward points", `−${inr(o.points_discount)}`)}{line("Delivery", Number(o.shipping_total) ? inr(o.shipping_total) : "Free")}{Number(o.cod_fee) > 0 && line("Cash on delivery fee", inr(o.cod_fee))}<div className="mt-1 border-t pt-2 text-lg">{line("Total", inr(o.grand_total))}</div><p className="text-sm text-muted">Includes {inr(o.tax_total)} GST. {o.payment_method === "cod" ? "Cash on delivery" : o.payment_method === "offline" ? "Paid by bank transfer" : o.payment_status === "paid" ? "Paid online" : `Online payment: ${titleCase(o.payment_status).toLowerCase()}`}.</p></dl>
          <div><h3 className="mb-1 text-base">Delivering to</h3><AddressLines a={o.shipping_address} className="text-sm not-italic text-muted" /></div>
          {o.eta_text && <p className="text-sm">Courier estimate: <b>{o.eta_text}</b></p>}
          <Link href={`/support?order=${o.number}`} className="link inline-block min-h-[24px] text-sm">Get help with this order</Link>
        </aside>
      </div>
      <Overlay open={!!sheet} onOpenChange={() => setSheet("")} title={sheet === "cancel" ? "Cancel this order?" : "Return items"} description={sheet === "cancel" ? (Number(o.grand_total) > 0 && o.payment_status === "paid" ? "We will check that it has not been packed, then refund the full amount to your original payment method." : "Your items go back on sale straight away.") : `Items must be unused, with their packaging. You can return them within ${store.return_window_days} days of delivery.`}>
        {sheet && <Ask kind={sheet} o={o} done={(x) => { setO(x); setSheet(""); toast.success(sheet === "cancel" ? "We have your cancellation" : "We have your return request"); }} />}
      </Overlay>
    </div>
  );
}

function Ask({ kind, o, done }: { kind: "cancel" | "return"; o: Order; done: (o: Order) => void }) {
  const { busy, run, error } = useAction(), [items, setItems] = useState<Record<number, number>>({}), [reason, setReason] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const body = kind === "cancel" ? { reason } : { reason, items: Object.entries(items).filter(([, q]) => q > 0).map(([id, qty]) => ({ order_item_id: Number(id), qty })) };
    const r = await run(() => api<Order>("POST", `/orders/${o.number}/${kind}`, { body, headers: tokenHeader(o.number) }), { quiet: true });
    if (r) done(r);
  };
  return (
    <form method="post" onSubmit={submit} className="space-y-4">
      {kind === "return" && <fieldset><legend className="mb-1 font-semibold">What are you returning?</legend>{o.items.filter((i) => i.returnable_qty > 0).map((i) => <div key={i.id} className="flex items-center justify-between gap-3 border-b py-2"><Check label={i.name} checked={!!items[i.id]} onChange={(e) => setItems((x) => ({ ...x, [i.id]: e.target.checked ? i.returnable_qty : 0 }))} />{items[i.id] > 0 && i.returnable_qty > 1 && <select aria-label={`How many of ${i.name}`} value={items[i.id]} onChange={(e) => setItems((x) => ({ ...x, [i.id]: Number(e.target.value) }))} className="h-10 rounded-md border bg-bg px-2">{Array.from({ length: i.returnable_qty }, (_, n) => <option key={n}>{n + 1}</option>)}</select>}</div>)}</fieldset>}
      <Textarea label={kind === "cancel" ? "Why are you cancelling?" : "What is wrong with it?"} required minLength={kind === "cancel" ? 3 : 5} maxLength={500} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
      {error && <Notice tone="bad">{error.message}</Notice>}
      <Button type="submit" block busy={busy} variant={kind === "cancel" ? "danger" : "primary"} disabled={kind === "return" && !Object.values(items).some((q) => q > 0)}>{kind === "cancel" ? "Cancel order" : "Request return"}</Button>
    </form>
  );
}
