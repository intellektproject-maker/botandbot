import type { Metadata } from "next";
import { CompareTable } from "@/components/shop/compare-table";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Compare products", robots: { index: false } };
export default function Page() {
  return <div className="wrap pb-10"><Crumbs items={[{ name: "Compare" }]} /><Heading as="h1" title="Compare side by side" sub="Up to four products. Turn on the switch to see only what differs." /><CompareTable /></div>;
}
