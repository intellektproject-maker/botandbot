import type { Metadata } from "next";
import Image from "next/image";
import { QuoteForm } from "@/components/content/forms";
import { Crumbs } from "@/components/ui/bits";
import { getStore } from "@/lib/server";

export const metadata: Metadata = { title: "Bulk orders for schools, labs and companies", description: "Quantity prices, GST invoices and purchase orders for schools, colleges, labs and companies in India.", alternates: { canonical: "/bulk-orders" } };
const STEPS = [["Send your list", "Pick products or describe what you need."], ["Get a quotation", "You receive prices with GST, delivery and how long they are valid."], ["Accept online", "Pay online, or attach a purchase order and pay by bank transfer."], ["Receive a GST invoice", "It carries your GSTIN, so that your organisation can claim tax credit where the rules allow."]];
const BUYERS = [
  { key: "buyer-school", name: "Schools", text: "Kits per table, spare parts and one invoice for the whole lab." },
  { key: "buyer-college", name: "Colleges and research labs", text: "Purchase orders, project lists for a full batch and parts for one-off builds." },
  { key: "buyer-company", name: "Companies", text: "Quantity prices, GST invoices and repeat orders for prototypes and small runs." },
];
export default async function Page() {
  const { home, contact, artwork } = await getStore(), buyers = BUYERS.map((b) => ({ ...b, url: artwork.pictures[b.key] }));
  return (
    <div className="wrap pb-10"><Crumbs items={[{ name: "Bulk orders" }]} />
      <div className="panel grid overflow-hidden md:grid-cols-2"><div className="flex flex-col justify-center p-6 sm:p-10"><h1 className="text-[1.75rem] sm:text-[2.5rem]">Buying for a lab, class or product?</h1><p className="mt-3 max-w-lg text-lg text-muted">Tell us what you need and how many. We send a quotation you can accept online.</p>{contact.phone && <p className="mt-5">Rather talk? Call <a href={`tel:${contact.phone.replace(/\s/g, "")}`} className="link">{contact.phone}</a></p>}</div>{home.bulk_image && <div className="relative aspect-[16/9] md:aspect-auto md:min-h-72"><Image src={home.bulk_image} alt="" fill loading="eager" fetchPriority="high" sizes="(min-width:768px) 680px, 100vw" className="object-cover" /></div>}</div>
      <ol className="grid gap-x-8 gap-y-6 py-9 sm:grid-cols-2 lg:grid-cols-4">{STEPS.map(([a, b], i) => <li key={a} className="border-t-2 border-ink pt-4"><span className="num text-sm text-muted">Step {i + 1}</span><b className="mt-0.5 block text-lg">{a}</b><p className="mt-1 text-[length:var(--body)] text-muted">{b}</p></li>)}</ol>
      {buyers.every((b) => b.url) && <ul className="mb-10 grid gap-5 sm:grid-cols-3">{buyers.map((b) => <li key={b.key} className="panel overflow-hidden"><div className="relative aspect-[4/3]"><Image src={b.url} alt="" fill sizes="(min-width:640px) 440px, 100vw" className="object-cover" /></div><div className="p-5"><h2 className="text-lg">{b.name}</h2><p className="mt-1 text-[length:var(--body)] text-muted">{b.text}</p></div></li>)}</ul>}
      <div className="panel mx-auto max-w-4xl p-5 sm:p-8"><QuoteForm bulk /></div>
    </div>
  );
}
