import type { Metadata } from "next";
import { Track } from "@/components/checkout/track";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Track your order", description: "See where your order is with its number and your email.", alternates: { canonical: "/track" } };
export default async function Page({ searchParams }: { searchParams: Promise<{ order?: string }> }) {
  return <div className="wrap max-w-5xl pb-10"><Crumbs items={[{ name: "Track an order" }]} /><Heading as="h1" title="Where is my order?" sub="Enter the order number from your confirmation and the email you used." /><Track number={String((await searchParams).order ?? "").slice(0, 30)} /></div>;
}
