import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ListingPage } from "@/components/shop/listing-page";
import type { Search } from "@/lib/listing";
import { get } from "@/lib/server";
import type { Home } from "@/lib/types";

type Props = { params: Promise<{ slug: string }>; searchParams: Search };
const load = async (slug: string) => (await get<Home["brands"]>("/brands", 60)).find((b) => b.slug === slug) ?? notFound();

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const b = await load((await params).slug);
  return { title: `${b.name} products`, description: b.description || `Shop ${b.name} robotics and electronics parts in India.`, alternates: { canonical: `/brands/${b.slug}` } };
}
export default async function Page({ params, searchParams }: Props) {
  const b = await load((await params).slug);
  return <ListingPage title={b.name} sub={b.description} searchParams={searchParams} fixed={{ brand: b.slug }} crumbs={[{ name: "Brands", href: "/brands" }, { name: b.name }]} />;
}
