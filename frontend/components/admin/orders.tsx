"use client";
import { FileText, Printer, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { Load } from "@/components/account/load";
import { useLoad } from "@/components/account/use-load";
import { useAction, useShop } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/field";
import { Overlay } from "@/components/ui/overlay";
import { api, download, message } from "@/lib/api";
import { dayTime, day, inr, titleCase } from "@/lib/format";
import type { Money, Order, OrderSummary } from "@/lib/types";
import { useCan } from "./shell";
import { Confirm, List, Page, Panel, Status, Table, useRefs, type Col } from "./ui";

export const save = (path: string, name: string) => download(path, name).catch((e) => toast.error(message(e)));
type Row = OrderSummary & { customer: string; email: string; state: string; attention: string };
const STATUS: [string, string][] = [["", "All orders"], ["payment_confirmed,confirmed,processing", "To pack"], ["packed,ready", "Ready to send"], ["shipped,in_transit,out_for_delivery", "On the way"], ["delivered", "Delivered"], ["return_requested,return_approved,returned", "Returns"], ["pending_payment,payment_failed", "Not paid yet"], ["cancelled", "Cancelled"], ["refund_initiated,refunded", "Refunds"]];

export function Orders() {
  const router = useRouter(), { store } = useShop(), can = useCan(), states = new Map(store.states.map((s) => [s.code, s.name]));
  const cols: Col<Row>[] = [
    { head: "Order", cell: (o) => <Link href={`/admin/orders/${o.number}`} className="num font-medium hover:text-link">{o.number}{o.attention && <TriangleAlert className="ml-1.5 inline size-4 text-warn" aria-label="Needs a decision" />}</Link> },
    { head: "Placed", cell: (o) => <span className="num text-muted">{dayTime(o.created_at)}</span> },
    { head: "Customer", wide: true, cell: (o) => <><span className="line-clamp-1">{o.customer}</span><span className="line-clamp-1 text-sm text-muted">{states.get(o.state)}</span></> },
    { head: "Items", num: true, cell: (o) => o.item_count }, { head: "Total", num: true, cell: (o) => inr(o.grand_total) },
    { head: "Payment", cell: (o) => <Status v={o.payment_status} label={o.payment_method === "cod" && o.payment_status !== "paid" ? "Collect on delivery" : undefined} /> }, { head: "Status", cell: (o) => <Status v={o.status} label={o.status_label} /> },
  ];
  return <Page title="Orders" actions={can("reports.view") && <Button variant="outline" asChild><Link href="/admin/reports">Export orders</Link></Button>}>
    <List<Row> path="/admin/orders" cols={cols} search="Order number, name, email or phone" onRow={(o) => router.push(`/admin/orders/${o.number}`)} empty="No orders match. Clear the search or choose another status."
      filters={[{ key: "status", label: "Show", options: STATUS }, { key: "attention", label: "Problems", options: [["", "Any"], ["true", "Needs a decision"]] }]} /></Page>;
}

type Ship = { id: number; direction: string; provider: string; courier: string; awb: string | null; status: string; label_url: string; tracking_url: string; pickup: string | null; ndr_reason: string; ndr_action: string; events: { status: string; location: string; description: string; at: string }[] };
export type ReturnRow = { id: number; number: string; kind: string; status: string; reason: string; note: string; order: string; customer: string; at: string; items_value: Money; items: { id: number; name: string; sku: string; qty: number; disposition: string }[] };
type Detail = Omit<Order, "shipments"> & {
  id: number; attention: string; internal_notes: { by: string; at: string; text: string }[]; customer_note: string; next_steps: string[]; can_staff_cancel: boolean; parcel: { weight_g: number; length_cm: string; width_cm: string; height_cm: string }; shipments: Ship[]; return_requests: ReturnRow[]; shiprocket_ready: boolean;
  history: { kind: string; from: string; to: string; note: string; actor: string; at: string }[]; payments: { id: number; provider: string; mode: string; status: string; payment_id: string | null; method: string; amount: Money; refunded: Money; at: string; error: string }[]; refund_rows: { id: number; amount: Money; status: string; reason: string; error: string; at: string }[];
};
const STEP: Record<string, string> = { processing: "Start packing", packed: "Mark as packed", ready: "Ready for pickup" };

export function OrderPage({ number }: { number: string }) {
  const q = useLoad<Detail>(`/admin/orders/${number}`);
  return <Load q={q}>{(o) => <OrderDetail o={o} set={q.setData} />}</Load>;
}
function OrderDetail({ o, set }: { o: Detail; set: (o: Detail) => void }) {
  const can = useCan(), { store } = useShop(), { busy, run } = useAction(), states = useMemo(() => new Map(store.states.map((s) => [s.code, s.name])), [store.states]), [note, setNote] = useState("");
  const act = (path: string, body: unknown, ok: string) => run(async () => { set(await api<Detail>("POST", `/admin/orders/${o.number}${path}`, { body })); toast.success(ok); return true; });
  const direct = async (path: string, body: unknown, ok: string) => { set(await api<Detail>("POST", `/admin/orders/${o.number}${path}`, { body })); toast.success(ok); };
  const sending = ["confirmed", "processing", "packed", "ready"].includes(o.status) && !o.shipments.some((s) => s.direction === "forward" && s.status !== "cancelled"), paid = o.payments.reduce((n, p) => n + (p.status === "captured" || p.status === "paid" || Number(p.refunded) > 0 ? Number(p.amount) - Number(p.refunded) : 0), 0);
  const where = (a: Order["shipping_address"]) => <address className="not-italic leading-relaxed"><b className="font-semibold">{a.name}</b><br />{a.line1}{a.line2 && <>, {a.line2}</>}<br />{a.city}, {states.get(a.state_code)} <span className="num">{a.pincode}</span><br /><a className="num link" href={`tel:${a.phone}`}>{a.phone}</a></address>;
  return (
    <Page back={{ href: "/admin/orders", name: "Orders" }} title={<span className="num flex flex-wrap items-center gap-3">{o.number}<Status v={o.status} label={o.status_label} /></span>} sub={`${dayTime(o.created_at)}, ${o.payment_method === "cod" ? "cash on delivery" : titleCase(o.payment_method).toLowerCase()}`}
      actions={<><Button variant="outline" onClick={() => save(`/admin/orders/${o.number}/packing-slip`, `packing-${o.number}.pdf`)}><Printer className="size-4" aria-hidden />Packing slip</Button>{o.invoice && <Button variant="outline" onClick={() => save(`/admin/orders/${o.number}/invoice`, `invoice-${o.number}.pdf`)}><FileText className="size-4" aria-hidden />GST invoice</Button>}
        {can("orders.manage") && o.next_steps.map((s, i) => <Button key={s} busy={busy} variant={i === 0 && !["packed", "ready"].includes(o.status) ? "primary" : "outline"} onClick={() => act("/status", { status: s, note: "" }, `Order is now ${titleCase(s).toLowerCase()}`)}>{STEP[s] ?? titleCase(s)}</Button>)}{sending && can("shipments.manage") && <ShipForm o={o} set={set} />}</>}>
      {o.attention && <Notice tone="warn" className="mb-4"><b className="font-semibold">This order needs a decision.</b> {o.attention}{can("orders.manage") && <div className="mt-2"><Confirm size="sm" label="Mark as dealt with" title="What did you do?" yes="Save" reason="Note for the record" onYes={(n) => direct("/resolve-attention", { note: n }, "Marked as dealt with")}>The note is kept in the order history with your name.</Confirm></div>}</Notice>}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[1fr_360px]">
        <div className="min-w-0 space-y-4">
          <section className="panel overflow-hidden"><Table caption="Items" rows={o.items} cols={[
            { head: "Item", wide: true, cell: (i) => <>{i.slug ? <Link href={`/products/${i.slug}`} className="font-medium hover:text-link">{i.name}</Link> : <span className="font-medium">{i.name}</span>}<span className="block text-sm text-muted"><span className="font-mono text-xs">{i.sku}</span>{i.kit_name && `, part of ${i.kit_name}`}</span></> },
            { head: "Price", num: true, cell: (i) => inr(i.unit_price) }, { head: "Qty", num: true, cell: (i) => <b className="font-semibold">{i.qty}</b> }, { head: "GST", num: true, cell: (i) => `${Number(i.gst_rate)}%` }, { head: "Total", num: true, cell: (i) => inr(i.line_total) }]} />
            <dl className="num ml-auto grid max-w-sm grid-cols-[1fr_auto] gap-x-8 gap-y-1.5 border-t p-4 text-[length:var(--body)]">
              {([["Items", o.items_total], [`Coupon ${o.coupon_code}`, o.coupon_discount, true], ["Points", o.points_discount, true], ["Delivery", o.shipping_total], ["Cash on delivery fee", o.cod_fee]] as [string, Money, boolean?][]).filter(([n, v]) => n === "Items" || Number(v)).map(([n, v, minus]) => <div key={n} className="contents"><dt className="text-muted">{n}</dt><dd className="text-right">{minus && "-"}{inr(v)}</dd></div>)}
              <dt className="border-t pt-2 font-semibold">Total</dt><dd className="border-t pt-2 text-right font-semibold">{inr(o.grand_total)}</dd><dt className="text-sm text-muted">GST inside the total</dt><dd className="text-right text-sm text-muted">{inr(o.tax_total)}</dd></dl>
          </section>
          {o.shipments.map((s) => <Shipment key={s.id} s={s} set={set} />)}
          {o.return_requests.length > 0 && <Panel title="Returns and cancellations"><ul className="divide-y">{o.return_requests.map((r) => <li key={r.id} className="flex flex-wrap items-center gap-3 py-2.5"><Link href="/admin/returns" className="num font-medium hover:text-link">{r.number}</Link><Status v={r.status} /><span className="text-muted">{r.reason}</span><span className="num ml-auto">{inr(r.items_value)}</span></li>)}</ul></Panel>}
          {can("payments.view") && <Panel title="Payments" action={<div className="flex gap-2">{can("payments.refund") && o.payment_status !== "paid" && !["cancelled", "refunded"].includes(o.status) && <Offline o={o} set={set} />}{can("payments.refund") && paid > 0 && <RefundForm o={o} set={set} max={paid} />}</div>}>
            {o.payments.length ? <ul className="divide-y">{o.payments.map((p) => <li key={p.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5"><Status v={p.status} /><span className="num font-medium">{inr(p.amount)}</span><span className="text-muted">{titleCase(p.provider)}{p.method && `, ${p.method}`}{p.mode && p.mode !== "live" && ` (${p.mode} mode)`}</span>{p.payment_id && <span className="font-mono text-xs text-muted">{p.payment_id}</span>}<span className="num ml-auto text-sm text-muted">{dayTime(p.at)}</span>{p.error && <p className="w-full text-sm text-bad">{p.error}</p>}</li>)}</ul> : <p className="text-muted">No payment has been recorded.</p>}
            {o.refund_rows.length > 0 && <><h3 className="mb-1 mt-4 text-[length:var(--body)]">Refunds</h3><ul className="divide-y">{o.refund_rows.map((r) => <li key={r.id} className="flex flex-wrap items-center gap-3 py-2.5"><Status v={r.status} /><span className="num font-medium">{inr(r.amount)}</span><span className="text-muted">{r.reason}</span><span className="num ml-auto text-sm text-muted">{dayTime(r.at)}</span>{r.error && <p className="w-full text-sm text-bad">{r.error}</p>}</li>)}</ul></>}
          </Panel>}
          <Panel title="History"><ol className="space-y-3">{[...o.history].reverse().map((h, i) => <li key={i} className="grid grid-cols-1 gap-x-4 sm:grid-cols-[150px_1fr]"><span className="num text-sm text-muted">{dayTime(h.at)}</span><span><span className="font-medium">{h.kind === "payment" ? `Payment: ${titleCase(h.to).toLowerCase()}` : titleCase(h.to)}</span>{h.note && <span className="text-muted">. {h.note}</span>}<span className="block text-sm text-muted">{h.actor}</span></span></li>)}</ol></Panel>
        </div>
        <div className="space-y-4">
          <Panel title="Customer">{where(o.shipping_address)}<p className="mt-2 break-words"><a className="link" href={`mailto:${o.email}`}>{o.email}</a></p>{o.gstin && <p className="mt-2 text-sm">{o.company_name}<br />GSTIN <span className="font-mono">{o.gstin}</span></p>}{o.customer_note && <Notice className="mt-3">{o.customer_note}</Notice>}</Panel>
          {JSON.stringify(o.billing_address) !== JSON.stringify(o.shipping_address) && <Panel title="Billing address">{where(o.billing_address)}</Panel>}
          <Panel title="Delivery"><p>{o.shipping_method}</p>{o.eta_text && <p className="text-sm text-muted">{o.eta_text}</p>}<p className="num mt-2 text-sm text-muted">About {(o.parcel.weight_g / 1000).toFixed(2)} kg packed</p></Panel>
          <Panel title="Staff notes"><ul className="space-y-3">{o.internal_notes.map((n, i) => <li key={i} className="rounded-md bg-surface p-3"><p className="whitespace-pre-wrap">{n.text}</p><p className="mt-1 text-sm text-muted">{n.by}, {dayTime(n.at)}</p></li>)}</ul>
            <form method="post" className="mt-3 space-y-2" onSubmit={async (e) => { e.preventDefault(); if (await act("/notes", { note }, "Note added")) setNote(""); }}><Textarea label="Add a note" hideLabel rows={2} placeholder="Only staff can see this" value={note} onChange={(e) => setNote(e.target.value)} required maxLength={1000} /><Button type="submit" size="sm" variant="outline" busy={busy}>Add note</Button></form></Panel>
          {o.can_staff_cancel && can("orders.manage") && <Confirm variant="danger" danger label="Cancel this order" title={`Cancel ${o.number}?`} yes="Cancel the order" reason="Reason, sent to the customer" onYes={(n) => direct("/cancel", { note: n }, "Order cancelled")}>Stock goes back on sale. If the customer has paid, start their refund from the Payments box afterwards.</Confirm>}
        </div>
      </div>
    </Page>
  );
}

function ShipForm({ o, set }: { o: Detail; set: (o: Detail) => void }) {
  const [open, setOpen] = useState(false), { busy, run, errorFor } = useAction(), houses = useRefs("warehouses");
  const [f, setF] = useState({ provider: o.shiprocket_ready ? "shiprocket" : "manual", weight_g: String(o.parcel.weight_g), length_cm: String(Number(o.parcel.length_cm)), width_cm: String(Number(o.parcel.width_cm)), height_cm: String(Number(o.parcel.height_cm)), courier: "", awb: "", tracking_url: "", warehouse_id: "" });
  const put = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  return (
    <><Button onClick={() => setOpen(true)}>Send the parcel</Button>
      <Overlay open={open} onOpenChange={setOpen} title="Send the parcel" description="Measure the packed box. Couriers charge for the larger of real and volume weight.">
        <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const r = await run(() => api<{ order: Detail; warnings: string[] }>("POST", `/admin/orders/${o.number}/ship`, { body: { ...f, weight_g: Number(f.weight_g), warehouse_id: f.warehouse_id ? Number(f.warehouse_id) : null } })); if (r) { set(r.order); setOpen(false); toast.success("Shipment created"); r.warnings.forEach((w) => toast.warning(w)); } }}>
          <Select label="Booked with" required value={f.provider} onChange={put("provider")} hint={o.shiprocket_ready ? undefined : "Add the Shiprocket keys to book couriers from here."}><option value="manual">I booked the courier myself</option><option value="shiprocket" disabled={!o.shiprocket_ready}>Shiprocket</option></Select>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4"><Input label="Weight (g)" required type="number" min={1} value={f.weight_g} onChange={put("weight_g")} error={errorFor("weight_g")} /><Input label="Length (cm)" required type="number" min={1} step="0.1" value={f.length_cm} onChange={put("length_cm")} /><Input label="Width (cm)" required type="number" min={1} step="0.1" value={f.width_cm} onChange={put("width_cm")} /><Input label="Height (cm)" required type="number" min={1} step="0.1" value={f.height_cm} onChange={put("height_cm")} /></div>
          {f.provider === "manual" && <><div className="grid grid-cols-1 gap-3 sm:grid-cols-2"><Input label="Courier" required value={f.courier} onChange={put("courier")} placeholder="Name of the courier" /><Input label="Tracking number" required value={f.awb} onChange={put("awb")} error={errorFor("awb")} /></div><Input label="Tracking page" type="url" value={f.tracking_url} onChange={put("tracking_url")} placeholder="https://" error={errorFor("tracking_url")} /></>}
          {houses.length > 1 && <Select label="Sent from" value={f.warehouse_id} onChange={put("warehouse_id")}><option value="">Default warehouse</option>{houses.map((h) => <option key={h.id} value={h.id}>{h.label}</option>)}</Select>}
          <Button type="submit" block busy={busy}>{f.provider === "manual" ? "Mark as shipped" : "Book with Shiprocket"}</Button><p className="text-sm text-muted">The customer gets an email with the tracking details.</p>
        </form>
      </Overlay></>
  );
}
function Shipment({ s, set }: { s: Ship; set: (o: Detail) => void }) {
  const can = useCan(), { busy, run } = useAction(), [f, setF] = useState({ status: "in_transit", location: "", note: "" }), [ndr, setNdr] = useState("");
  const go = (path: string, body: unknown, ok: string) => run(async () => { set(await api<Detail>("POST", `/admin/shipments/${s.id}${path}`, { body })); toast.success(ok); }), closed = ["delivered", "cancelled", "rto_delivered", "lost"].includes(s.status);
  return (
    <Panel title={<span className="flex flex-wrap items-center gap-2.5">{s.direction === "reverse" ? "Return pickup" : "Parcel"}<Status v={s.status} /></span>} action={<div className="flex flex-wrap gap-2">{s.label_url && <Button size="sm" variant="outline" asChild><a href={s.label_url} target="_blank" rel="noreferrer">Shipping label</a></Button>}{can("shipments.manage") && s.provider !== "manual" && !closed && <Button size="sm" variant="outline" busy={busy} onClick={() => go("/refresh", undefined, "Tracking checked")}>Refresh tracking</Button>}{can("shipments.manage") && !closed && <Confirm size="sm" variant="ghost" label="Cancel" title="Cancel this shipment?" yes="Cancel shipment" danger onYes={async () => { set(await api<Detail>("POST", `/admin/shipments/${s.id}/cancel`)); toast.success("Shipment cancelled"); }}>The order goes back to packing, and you can book again.</Confirm>}</div>}>
      <p>{s.courier || titleCase(s.provider)} {s.awb && <span className="font-mono text-sm">{s.awb}</span>} {s.tracking_url && <a className="link ml-2 text-sm" href={s.tracking_url} target="_blank" rel="noreferrer">Track</a>}</p>{s.pickup && <p className="text-sm text-muted">Pickup on {day(s.pickup)}</p>}
      {s.events.length > 0 && <ol className="mt-3 space-y-2 border-t pt-3">{s.events.map((e, i) => <li key={i} className="text-[length:var(--body)]"><span className="font-medium">{e.status}</span>{e.location && `, ${e.location}`}<span className="num text-sm text-muted"> {dayTime(e.at)}</span>{e.description && <span className="block text-sm text-muted">{e.description}</span>}</li>)}</ol>}
      {s.status === "ndr" && can("shipments.manage") && <form method="post" className="mt-4 rounded-md bg-warn-bg p-4" onSubmit={(e) => { e.preventDefault(); void go("/ndr", { action: (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value"), comment: ndr }, "Instruction saved"); }}><p className="mb-2 font-medium">Delivery failed. {s.ndr_reason}</p><Input label="What the customer said" required minLength={3} value={ndr} onChange={(e) => setNdr(e.target.value)} /><div className="mt-3 flex gap-2"><Button size="sm" type="submit" value="re-attempt" busy={busy}>Try again</Button><Button size="sm" variant="outline" type="submit" value="return" busy={busy}>Bring it back</Button></div></form>}
      {s.provider === "manual" && !closed && can("shipments.manage") && <form method="post" className="mt-4 grid grid-cols-1 gap-3 border-t pt-4 sm:grid-cols-[180px_1fr_1fr_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); void go("/track", f, "Tracking updated"); }}><Select label="New status" required value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>{[["in_transit", "In transit"], ["out_for_delivery", "Out for delivery"], ["delivered", "Delivered"], ["ndr", "Delivery failed"], ["rto", "Coming back"], ["rto_delivered", "Back with us"], ["lost", "Lost"]].map(([v, n]) => <option key={v} value={v}>{n}</option>)}</Select><Input label="Place" value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} /><Input label="Note" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /><Button type="submit" variant="outline" busy={busy}>Update</Button></form>}
    </Panel>
  );
}
function Offline({ o, set }: { o: Detail; set: (o: Detail) => void }) {
  const [open, setOpen] = useState(false), { busy, run } = useAction(), [f, setF] = useState({ amount: String(Number(o.grand_total)), method: o.payment_method === "cod" ? "COD remittance" : "Bank transfer", reference: "" });
  return <><Button size="sm" variant="outline" onClick={() => setOpen(true)}>Record a payment</Button><Overlay open={open} onOpenChange={setOpen} title="Record a payment" description="Use this only after the money has reached your account."><form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const r = await run(() => api<Detail>("POST", `/admin/orders/${o.number}/offline-payment`, { body: f })); if (r) { set(r); setOpen(false); toast.success("Payment recorded"); } }}>
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2"><Input label="Amount received" required type="number" step="0.01" min={0.01} value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /><Select label="How it came" required value={f.method} onChange={(e) => setF({ ...f, method: e.target.value })}>{["Bank transfer", "UPI", "Cheque", "Cash", "COD remittance"].map((m) => <option key={m}>{m}</option>)}</Select></div><Input label="Reference" required hint="The bank, UPI or remittance reference." value={f.reference} onChange={(e) => setF({ ...f, reference: e.target.value })} /><Button block type="submit" busy={busy}>Record payment</Button></form></Overlay></>;
}
function RefundForm({ o, set, max }: { o: Detail; set: (o: Detail) => void; max: number }) {
  const due = o.return_requests.find((r) => ["received", "approved"].includes(r.status)), [open, setOpen] = useState(false), { busy, run } = useAction(), [key] = useState(() => crypto.randomUUID()), [n, setN] = useState(0);
  const [f, setF] = useState({ amount: String(due ? Math.min(max, Number(due.items_value)) : max), reason: due ? `Return ${due.number}` : "" });
  return <><Button size="sm" variant="outline" onClick={() => setOpen(true)}>Refund</Button><Overlay open={open} onOpenChange={setOpen} title={`Refund ${o.number}`} description={`Up to ${inr(max)} can be refunded. It goes back to the way the customer paid.`}><form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const r = await run(() => api<Detail>("POST", `/admin/orders/${o.number}/refund`, { body: { ...f, return_id: due?.id ?? null }, headers: { "Idempotency-Key": `${key}-${n}` } })); if (r) { set(r); setN(n + 1); setOpen(false); toast.success("Refund started"); } }}>
    <Input label="Amount" required type="number" step="0.01" min={0.01} max={max} value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /><Input label="Reason" required minLength={3} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /><Button block type="submit" variant="danger" busy={busy}>Refund {inr(f.amount || 0)}</Button><p className="text-sm text-muted">A refund cannot be taken back. Pressing twice does not refund twice.</p></form></Overlay></>;
}
