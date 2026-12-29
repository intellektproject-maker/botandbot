import type { Metadata } from "next";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";

export const metadata: Metadata = { title: "Offers", description: "Current offers on robotics kits, boards, sensors, motors and components.", alternates: { canonical: "/offers" } };

export default function Page({ searchParams }: { searchParams: Search }) {
  return <ListingPage header="page-offers" title="Offers" sub="Everything with a lower price today." searchParams={searchParams} fixed={{ offer: "true", sort: "popularity" }} />;
}
