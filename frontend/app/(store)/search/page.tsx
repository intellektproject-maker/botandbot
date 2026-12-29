import type { Metadata } from "next";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";

export const metadata: Metadata = { title: "Search", robots: { index: false, follow: true } };

export default async function Page({ searchParams }: { searchParams: Search }) {
  const q = String((await searchParams).q ?? "").slice(0, 200);
  return <ListingPage title={q ? `Results for “${q}”` : "Search"} searchParams={searchParams} fixed={{}} crumbs={[{ name: "Search" }]} emptyText="Check the spelling, try a more general word, or describe what the part should do." />;
}
