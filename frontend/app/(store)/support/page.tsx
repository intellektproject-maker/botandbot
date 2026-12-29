import { FileText, Package, RotateCcw, Truck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { ContactLines } from "@/components/content/contact";
import { TicketForm } from "@/components/content/forms";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Help and support", description: "Track an order, return an item or ask our team a question.", alternates: { canonical: "/support" } };
export default function Page() {
  const quick = [["/track", "Track an order", Truck], ["/account/orders", "Cancel or return", RotateCcw], ["/account/invoices", "Get an invoice", FileText], ["/faq", "Common questions", Package]] as const;
  return <div className="wrap pb-10"><Crumbs items={[{ name: "Support" }]} /><Heading as="h1" title="How can we help?" /><ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">{quick.map(([h, n, Icon]) => <li key={h}><Link href={h} className="lift block h-full rounded-xl bg-surface p-5 font-semibold"><Icon className="mb-3 size-6 text-link" aria-hidden />{n}</Link></li>)}</ul><div className="mt-12 grid gap-12 lg:grid-cols-[1fr_340px]"><section><h2 className="mb-5 text-2xl">Send us a message</h2><TicketForm /></section><ContactLines /></div></div>;
}
