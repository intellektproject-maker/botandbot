import type { Metadata } from "next";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";

export const metadata: Metadata = { title: "Robot kits", description: "Robotics, Arduino, ESP32, IoT and STEM kits you can customise part by part.", alternates: { canonical: "/kits" } };

export default function Page({ searchParams }: { searchParams: Search }) {
  return <ListingPage header="page-kits" title="Robot kits" sub="Swap a part, change a quantity or add an extra. Price and stock follow your changes." searchParams={searchParams} fixed={{ kind: "kit" }} />;
}
