import type { Metadata } from "next";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";

export const metadata: Metadata = { title: "New arrivals", description: "New robotics parts, boards, sensors and electronic components in India.", alternates: { canonical: "/new-arrivals" } };

export default function Page({ searchParams }: { searchParams: Search }) {
  return <ListingPage header="page-new-arrivals" title="New arrivals" sub="The latest parts to reach our shelves." searchParams={searchParams} fixed={{ sort: "newest" }} />;
}
