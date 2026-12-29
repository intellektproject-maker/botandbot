import type { Metadata } from "next";
import { QuoteForm } from "@/components/content/forms";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Bulk orders for schools, labs and companies", description: "Quantity prices, GST invoices and purchase orders for schools, colleges, labs and companies in India.", alternates: { canonical: "/bulk-orders" } };
export default function Page() {
  return <div className="wrap grid items-start gap-12 pb-10 lg:grid-cols-[1fr_340px]"><div><Crumbs items={[{ name: "Bulk orders" }]} /><Heading as="h1" title="Buying for a lab, class or product?" sub="Tell us what you need and how many. We send a quotation you can accept online." /><QuoteForm bulk /></div>
    <aside className="rounded-xl bg-navy p-7 text-white lg:mt-20"><h2 className="text-xl">How it works</h2><ol className="mt-5 space-y-5">{[["Send your list", "Pick products or describe what you need."], ["Get a quotation", "You receive prices with GST, delivery and how long they are valid."], ["Accept online", "Pay online, or attach a purchase order and pay by bank transfer."], ["Receive a GST invoice", "It carries your GSTIN, so that your organisation can claim tax credit where the rules allow."]].map(([a, b], i) => <li key={a} className="flex gap-4"><span className="num grid size-8 shrink-0 place-items-center rounded-full bg-brand font-bold">{i + 1}</span><div><b>{a}</b><p className="text-[15px] text-white/80">{b}</p></div></li>)}</ol></aside></div>;
}
