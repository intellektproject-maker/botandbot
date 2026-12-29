import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { Crumbs, Heading } from "@/components/ui/bits";
import { plural } from "@/lib/format";
import { get } from "@/lib/server";
import type { Home } from "@/lib/types";

export const metadata: Metadata = { title: "Brands", description: "Shop robotics and electronics parts by brand.", alternates: { canonical: "/brands" } };

export default async function Page() {
  const brands = await get<Home["brands"]>("/brands", 60);
  return (
    <div className="wrap pb-10">
      <Crumbs items={[{ name: "Brands" }]} /><Heading as="h1" title="Brands" />
      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">{brands.map((b) => <li key={b.slug}><Link href={`/brands/${b.slug}`} className="flex h-36 flex-col items-center justify-center gap-2 rounded-lg bg-tile p-4 text-center transition hover:bg-brand hover:text-white">{b.logo_url ? <Image src={b.logo_url} alt="" width={140} height={48} className="max-h-12 w-auto object-contain" /> : null}<b className="text-lg">{b.name}</b><span className="num text-sm">{plural(b.count, "product")}</span></Link></li>)}</ul>
    </div>
  );
}
