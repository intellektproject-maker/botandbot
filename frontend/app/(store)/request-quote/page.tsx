import type { Metadata } from "next";
import { QuoteForm } from "@/components/content/forms";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Request a quotation", description: "Ask for a price on any quantity, a part we do not list, or a custom kit.", alternates: { canonical: "/request-quote" } };
export default async function Page({ searchParams }: { searchParams: Promise<{ kind?: string }> }) { const kit = (await searchParams).kind === "custom_kit"; return <div className="wrap max-w-3xl pb-10"><Crumbs items={[{ name: "Request a quotation" }]} /><Heading as="h1" title={kit ? "Design a kit with us" : "Request a quotation"} sub={kit ? "Tell us what the kit should do. We plan the parts and send you a price." : "For larger quantities, parts we don't list yet, or a purchase order."} /><QuoteForm /></div>; }
