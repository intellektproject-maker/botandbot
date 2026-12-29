"use client";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { useAction } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/field";
import { Overlay } from "@/components/ui/overlay";
import { api } from "@/lib/api";
import { day, dayTime, inr, titleCase } from "@/lib/format";
import type { Money } from "@/lib/types";
import { save, type ReturnRow } from "./orders";
import { useCan } from "./shell";
import { List, Page, Status, useRefs, type Col } from "./ui";

const OrderLink = ({ n }: { n: string }) => <Link href={`/admin/orders/${n}`} className="num font-medium hover:text-link">{n}</Link>;
type ShipRow = { id: number; order: string; direction: string; provider: string; courier: string; awb: string | null; status: string; ndr_reason: string; label_url: string; at: string };
export function Shipments() {
  return <Page title="Shipments" sub="Open an order to book, track or cancel its parcel."><List<ShipRow> path="/admin/shipments" empty="No parcels here yet." filters={[{ key: "status", label: "Show", options: [["", "All parcels"], ["ndr", "Delivery failed"], ["shipped", "Shipped"], ["in_transit", "In transit"], ["out_for_delivery", "Out for delivery"], ["delivered", "Delivered"], ["rto", "Coming back"], ["cancelled", "Cancelled"]] }]}
    cols={[{ head: "Order", cell: (s) => <OrderLink n={s.order} /> }, { head: "Type", cell: (s) => (s.direction === "reverse" ? "Return pickup" : "Delivery") }, { head: "Courier", cell: (s) => s.courier || titleCase(s.provider) }, { head: "Tracking number", cell: (s) => <span className="font-mono text-sm">{s.awb ?? "Not given yet"}</span> }, { head: "Status", wide: true, cell: (s) => <><Status v={s.status} label={s.status === "ndr" ? "Delivery failed" : undefined} />{s.ndr_reason && <span className="ml-2 text-sm text-muted">{s.ndr_reason}</span>}</> }, { head: "Booked", cell: (s) => <span className="num text-muted">{dayTime(s.at)}</span> }]} /></Page>;
}

export function Returns() {
  const [open, setOpen] = useState<ReturnRow | null>(null), [v, setV] = useState(0);
  const cols: Col<ReturnRow>[] = [{ head: "Request", cell: (r) => <button type="button" onClick={() => setOpen(r)} className="num font-medium hover:text-link">{r.number}</button> }, { head: "Order", cell: (r) => <OrderLink n={r.order} /> }, { head: "Type", cell: (r) => (r.kind === "cancel" ? "Cancellation" : "Return") }, { head: "Customer", cell: (r) => r.customer }, { head: "Reason", wide: true, cell: (r) => <span className="line-clamp-1">{r.reason}</span> }, { head: "Value", num: true, cell: (r) => inr(r.items_value) }, { head: "Status", cell: (r) => <Status v={r.status} /> }, { head: "Asked", cell: (r) => <span className="num text-muted">{day(r.at)}</span> }];
  return <Page title="Returns and cancellations" sub="Approve the request, collect the item, check it, then refund from the order."><List<ReturnRow> path="/admin/returns" version={v} cols={cols} onRow={setOpen} empty="No requests here." filters={[{ key: "status", label: "Show", options: [["", "All"], ["requested", "New"], ["approved", "Approved"], ["received", "Received"], ["refunded", "Refunded"], ["rejected", "Rejected"]] }]} />{open && <ReturnPanel key={open.id} r={open} close={() => setOpen(null)} done={() => { setOpen(null); setV((x) => x + 1); }} />}</Page>;
}
function ReturnPanel({ r, close, done }: { r: ReturnRow; close: () => void; done: () => void }) {
  const { busy, run } = useAction(), can = useCan(), houses = useRefs("warehouses"), [note, setNote] = useState(r.note), [house, setHouse] = useState(""), [fate, setFate] = useState<Record<number, string>>(Object.fromEntries(r.items.map((i) => [i.id, "restock"])));
  const go = async (path: string, body: unknown, ok: string) => { const x = await run(() => api<{ warnings?: string[] }>("POST", `/admin/returns/${r.id}${path}`, { body })); if (x) { toast.success(ok); x.warnings?.forEach((w) => toast.warning(w)); done(); } };
  return (
    <Overlay open onOpenChange={(o) => !o && close()} side="right" title={r.number} description={`${r.customer}, order ${r.order}`} className="w-[min(100vw,32rem)]">
      <Status v={r.status} /><p className="mt-3">{r.reason}</p>
      <ul className="mt-4 divide-y border-y">{r.items.map((i) => <li key={i.id} className="py-3"><p className="font-medium">{i.name}</p><p className="text-sm text-muted"><span className="font-mono text-xs">{i.sku}</span>, quantity {i.qty}</p>{r.status === "approved" && r.kind === "return" && <Select wrap="mt-2" label="After checking" required value={fate[i.id]} onChange={(e) => setFate({ ...fate, [i.id]: e.target.value })}><option value="restock">Good, put back on sale</option><option value="damaged">Damaged</option></Select>}</li>)}</ul>
      <p className="num mt-3 flex justify-between font-semibold"><span>Value of these items</span>{inr(r.items_value)}</p>
      {r.status === "requested" && <div className="mt-5 space-y-3"><Input label="Message to the customer" value={note} onChange={(e) => setNote(e.target.value)} /><div className="flex gap-2"><Button busy={busy} onClick={() => go("/decide", { approve: true, note }, "Approved")}>Approve</Button><Button busy={busy} variant="danger" disabled={note.trim().length < 3} onClick={() => go("/decide", { approve: false, note }, "Rejected")}>Reject</Button></div><p className="text-sm text-muted">Write a message before you reject, so the customer knows why.</p></div>}
      {r.status === "approved" && r.kind === "return" && <div className="mt-5 space-y-3">{can("shipments.manage") && <Button variant="outline" busy={busy} onClick={() => go("/pickup", undefined, "Pickup arranged")}>Arrange a pickup</Button>}<Select label="Received at" required value={house} onChange={(e) => setHouse(e.target.value)}><option value="">Choose a warehouse</option>{houses.map((h) => <option key={h.id} value={h.id}>{h.label}</option>)}</Select><Button block busy={busy} disabled={!house} onClick={() => go("/receive", { warehouse_id: Number(house), items: fate }, "Received. You can refund it now.")}>The items are here and checked</Button></div>}
      {r.status === "received" && <Notice className="mt-5">Received and checked. <Link className="link" href={`/admin/orders/${r.order}`}>Open the order</Link> to refund.</Notice>}
    </Overlay>
  );
}

const payTabs = [{ href: "/admin/payments", name: "Payments" }, { href: "/admin/payments/refunds", name: "Refunds" }, { href: "/admin/payments/events", name: "Messages from Razorpay" }];
type Pay = { id: number; order: string; provider: string; mode: string; status: string; payment_id: string | null; method: string; amount: Money; refunded: Money; error: string; at: string };
export function Payments() {
  const { busy, run } = useAction(), [v, setV] = useState(0);
  return <Page title="Payments and refunds" tabs={payTabs} actions={<Button variant="outline" busy={busy} onClick={async () => { const r = await run(() => api<{ payments: number; refunds: number }>("POST", "/admin/payments/reconcile")); if (r) { toast.success(`Checked with Razorpay. ${r.payments + r.refunds} updated.`); setV((x) => x + 1); } }}>Check with Razorpay now</Button>}>
    <List<Pay> path="/admin/payments" version={v} empty="No payments yet." filters={[{ key: "status", label: "Show", options: [["", "All"], ["captured", "Paid"], ["created", "Started"], ["attempted", "Tried, not paid"], ["authorized", "On hold at the bank"]] }]} cols={[{ head: "Order", cell: (p) => <OrderLink n={p.order} /> }, { head: "Amount", num: true, cell: (p) => inr(p.amount) }, { head: "Refunded", num: true, cell: (p) => (Number(p.refunded) ? inr(p.refunded) : "") }, { head: "Status", cell: (p) => <Status v={p.status} /> }, { head: "Paid with", cell: (p) => <>{titleCase(p.provider)}{p.method && `, ${p.method}`}{p.mode && p.mode !== "live" && <span className="text-muted"> ({p.mode})</span>}</> }, { head: "Reference", cell: (p) => <span className="font-mono text-xs">{p.payment_id}</span> }, { head: "Date", cell: (p) => <span className="num text-muted">{dayTime(p.at)}</span> }]} /></Page>;
}
type Ref = { id: number; order: string; amount: Money; status: string; reason: string; refund_id: string | null; error: string; at: string };
export const Refunds = () => <Page title="Payments and refunds" tabs={payTabs}><List<Ref> path="/admin/refunds" empty="No refunds yet." cols={[{ head: "Order", cell: (r) => <OrderLink n={r.order} /> }, { head: "Amount", num: true, cell: (r) => inr(r.amount) }, { head: "Status", cell: (r) => <Status v={r.status} /> }, { head: "Reason", wide: true, cell: (r) => <>{r.reason}{r.error && <span className="block text-sm text-bad">{r.error}</span>}</> }, { head: "Reference", cell: (r) => <span className="font-mono text-xs">{r.refund_id}</span> }, { head: "Date", cell: (r) => <span className="num text-muted">{dayTime(r.at)}</span> }]} /></Page>;
type Ev = { id: number; event_id: string; type: string; status: string; error: string; at: string };
export const PaymentEvents = () => <Page title="Payments and refunds" tabs={payTabs} sub="Every message Razorpay sends is kept here once, even if it is sent twice."><List<Ev> path="/admin/payment-events" empty="No messages yet." cols={[{ head: "Message", cell: (e) => <span className="font-mono text-sm">{e.type}</span> }, { head: "Status", cell: (e) => <Status v={e.status} /> }, { head: "Problem", wide: true, cell: (e) => e.error || "None" }, { head: "ID", cell: (e) => <span className="font-mono text-xs">{e.event_id}</span> }, { head: "Date", cell: (e) => <span className="num text-muted">{dayTime(e.at)}</span> }]} /></Page>;

const invTabs = [{ href: "/admin/invoices", name: "Invoices" }, { href: "/admin/invoices/credit-notes", name: "Credit notes" }];
type Inv = { id: number; number: string; order: string; date?: string; at?: string; customer?: string; gstin?: string; total?: Money; amount?: Money };
export const Invoices = () => <Page title="GST invoices" tabs={invTabs} actions={<Button variant="outline" asChild><Link href="/admin/reports?report=gst">GST report</Link></Button>}><List<Inv> path="/admin/invoices" empty="An invoice is made when an order is confirmed." cols={[{ head: "Invoice", cell: (i) => <span className="num font-medium">{i.number}</span> }, { head: "Date", cell: (i) => <span className="num text-muted">{day(i.date ?? i.at!)}</span> }, { head: "Order", cell: (i) => <OrderLink n={i.order} /> }, { head: "Customer", wide: true, cell: (i) => <>{i.customer}{i.gstin && <span className="block font-mono text-xs text-muted">{i.gstin}</span>}</> }, { head: "Total", num: true, cell: (i) => inr(i.total) }, { head: "", cell: (i) => <Button size="sm" variant="outline" onClick={() => save(`/admin/orders/${i.order}/invoice`, `${i.number.replaceAll("/", "-")}.pdf`)}>PDF</Button> }]} /></Page>;
export const CreditNotes = () => <Page title="GST invoices" tabs={invTabs}><List<Inv> path="/admin/credit-notes" empty="A credit note is made when an invoiced order is refunded." cols={[{ head: "Credit note", cell: (i) => <span className="num font-medium">{i.number}</span> }, { head: "Date", cell: (i) => <span className="num text-muted">{day(i.date ?? i.at!)}</span> }, { head: "Order", cell: (i) => <OrderLink n={i.order} /> }, { head: "Total", num: true, cell: (i) => inr(i.total ?? i.amount) }, { head: "", cell: (i) => <Button size="sm" variant="outline" onClick={() => save(`/admin/credit-notes/${i.id}/pdf`, `${i.number.replaceAll("/", "-")}.pdf`)}>PDF</Button> }]} /></Page>;
