import type { Metadata } from "next";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";

export const metadata: Metadata = { title: "All products", description: "Browse development boards, sensors, motors, batteries, tools and robotics kits with delivery across India.", alternates: { canonical: "/products" } };

export default function Page({ searchParams }: { searchParams: Search }) {
  return <ListingPage header="page-products" title="All products" sub="Every board, sensor, motor, tool and kit in the store." searchParams={searchParams} fixed={{}} />;
}
