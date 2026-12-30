"use client";
import { FileDown, Upload } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { useLoad } from "@/components/account/use-load";
import { AddressFields, blank, complete } from "@/components/checkout/address-form";
import { orderToken, pay } from "@/components/checkout/pay";
import { useAction, useShop } from "@/components/shop/provider";
import { Badge, Empty, Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check } from "@/components/ui/field";
import { api, download, message } from "@/lib/api";
import { day, inr, titleCase } from "@/lib/format";
import type { Address, Placed, Quotation } from "@/lib/types";

export function QuotationView({ number }: { number: string }) {
  const token = useSearchParams().get("token") ?? "", tail = token ? `?token=${encodeURIComponent(token)}` : "", { store, me } = useShop(), router = useRouter(), { data: q, error, setData } = useLoad<Quotation>(me === undefined ? null : `/quotations/${number}${tail}`), { busy, run, error: failed, errorFor } = useAction();
  const [ship, setShip] = useState<Address>(blank), [open, setOpen] = useState(false), [how, setHow] = useState<"razorpay" | "offline">("razorpay"), [agree, setAgree] = useState(false);
  if (error) return <Empty title="We could not open this quotation">Use the link from your email, or sign in with the account that asked for it.</Empty>;
  if (!q) return <Skeleton className="h-96" />;
  const live = q.status === "sent" && (!q.valid_until || new Date(`${q.valid_until}T23:59:59+05:30`) > new Date());
  const accept = async (e: React.FormEvent) => {
    e.preventDefault();
    const o = await run(() => api<Placed>("POST", `/quotations/${number}/accept${tail}`, { body: { shipping_address: { name: ship.name, phone: ship.phone, line1: ship.line1, line2: ship.line2, city: ship.city, state_code: ship.state_code, pincode: ship.pincode }, payment_method: how, accept_terms: agree } }), { quiet: true });
    if (!o) return;
    orderToken.set(o.order_number, o.access_token);
    let result = "placed";
    if (o.payment) try { result = await pay(o.payment, { name: store.branding.name, color: store.branding.color_primary }); } catch (x) { toast.error(message(x)); result = "closed"; }
    router.push(`/order/${o.order_number}?result=${result}`);
  };
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3"><h1 className="flex-1 font-mono text-2xl">{q.number}</h1><Badge tone={q.status === "sent" ? "warn" : q.status === "requested" ? "neutral" : "ok"} className="h-9 px-3">{titleCase(q.status)}</Badge>{q.status !== "requested" && <Button size="sm" variant="outline" onClick={() => download(`/quotations/${number}/pdf${tail}`, `${number}.pdf`).catch((e) => toast.error(message(e)))}><FileDown className="size-4" aria-hidden />PDF</Button>}</div>
      {q.status === "requested" && <Notice>Our team is preparing your prices. We email you when they are ready.</Notice>}
      {q.status === "sent" && !live && <Notice tone="warn">This quotation has expired. Reply to our email for new prices.</Notice>}
      {q.requirement && <p className="whitespace-pre-line rounded-lg bg-surface p-5">{q.requirement}</p>}
      {q.items.length > 0 && <div className="overflow-x-auto rounded-lg border"><table className="w-full min-w-[480px]"><thead><tr className="border-b bg-surface text-left text-sm"><th className="p-4">Product</th><th className="p-4 text-right">Quantity</th><th className="p-4 text-right">Our price</th><th className="p-4 text-right">Amount</th></tr></thead><tbody className="divide-y">{q.items.map((i) => <tr key={i.variant_id}><td className="p-4"><b>{i.name}</b><span className="block font-mono text-sm text-muted">{i.sku}</span></td><td className="num p-4 text-right">{i.qty}</td><td className="num p-4 text-right">{i.unit_price ? inr(i.unit_price) : "Being prepared"}</td><td className="num p-4 text-right font-semibold">{i.unit_price ? inr(Number(i.unit_price) * i.qty) : ""}</td></tr>)}{Number(q.shipping_charge) > 0 && <tr><td className="p-4" colSpan={3}>Delivery</td><td className="num p-4 text-right font-semibold">{inr(q.shipping_charge)}</td></tr>}{q.total && <tr className="bg-surface text-lg"><td className="p-4 font-bold" colSpan={3}>Total, including GST</td><td className="num p-4 text-right font-bold">{inr(q.total)}</td></tr>}</tbody></table></div>}
      {(q.valid_until || q.terms) && <p className="whitespace-pre-line text-muted">{q.valid_until && <>Valid until {day(q.valid_until)}. </>}{q.terms}</p>}
      {["sent", "accepted"].includes(q.status) && <label className="link inline-flex min-h-11 cursor-pointer items-center gap-2"><Upload className="size-4" aria-hidden />{q.has_po ? "Purchase order attached. Replace it" : "Attach your purchase order (PDF)"}<input type="file" accept="application/pdf" className="sr-only" onChange={async (e) => { const file = e.target.files?.[0]; if (!file) return; const form = new FormData(); form.set("file", file); if (await run(() => api("POST", `/quotations/${number}/purchase-order${tail}`, { form }))) { setData({ ...q, has_po: true }); toast.success("Purchase order attached"); } e.target.value = ""; }} /></label>}
      {live && !open && <div><Button size="lg" onClick={() => setOpen(true)}>Accept and order</Button></div>}
      {live && open && <form method="post" onSubmit={accept} className="space-y-5 rounded-lg border p-5 sm:p-7"><h2 className="text-xl">Where should it go?</h2><AddressFields value={ship} onChange={setShip} errorFor={errorFor} /><fieldset className="space-y-2"><legend className="mb-1 font-semibold">Payment</legend><label className="flex min-h-10 items-center gap-3"><input type="radio" name="how" checked={how === "razorpay"} onChange={() => setHow("razorpay")} className="size-4.5 accent-[var(--brand)]" />Pay online now</label><label className="flex min-h-10 items-center gap-3"><input type="radio" name="how" checked={how === "offline"} onChange={() => setHow("offline")} className="size-4.5 accent-[var(--brand)]" />Bank transfer or purchase order. We send the details and ship after we receive payment.</label></fieldset><Check required checked={agree} onChange={(e) => setAgree(e.target.checked)} label={<>I agree to the <Link href="/terms-and-conditions" target="_blank" className="link">terms</Link>, the <Link href="/cancellation-refund-policy" target="_blank" className="link">return policy</Link> and the <Link href="/privacy-policy" target="_blank" className="link">privacy policy</Link>.</>} />{failed && !failed.field && <Notice tone="bad">{failed.message}</Notice>}<Button type="submit" size="lg" busy={busy} disabled={!complete(ship)}>Place order for {inr(q.total)}</Button></form>}
    </div>
  );
}
