import type { Metadata } from "next";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";

export const metadata: Metadata = { title: "Best sellers", description: "The robotics and electronics parts Indian makers buy most.", alternates: { canonical: "/best-sellers" } };

export default function Page({ searchParams }: { searchParams: Search }) {
  return <ListingPage header="page-best-sellers" title="Best sellers" sub="Ranked by what customers actually order." searchParams={searchParams} fixed={{ sort: "popularity" }} />;
}
