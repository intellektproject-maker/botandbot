import type { Metadata } from "next";
import { ContactLines } from "@/components/content/contact";
import { TicketForm } from "@/components/content/forms";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Contact us", description: "Phone, email and address, or send us a message.", alternates: { canonical: "/contact" } };
export default function Page() { return <div className="wrap pb-10"><Crumbs items={[{ name: "Contact" }]} /><Heading as="h1" title="Talk to us" /><div className="grid gap-12 lg:grid-cols-[340px_1fr]"><ContactLines /><section><h2 className="mb-5 text-2xl">Send a message</h2><TicketForm /></section></div></div>; }
