import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { studio } from "@/components/art";
import { Crumbs, Heading } from "@/components/ui/bits";
import { getStore } from "@/lib/server";

export const metadata: Metadata = { title: "All categories", description: "Development boards, sensors, robotics, electronics, communication modules, power, tools and educational kits.", alternates: { canonical: "/categories" } };

export default async function Page() {
  const s = await getStore();
  return (
    <div className="wrap pb-10">
      <Crumbs items={[{ name: "All categories" }]} />
      <Heading as="h1" title="All categories" />
      <div className="grid gap-4 lg:grid-cols-2">
        {s.categories.map((c) => (
          <section key={c.slug} className="panel grid overflow-hidden sm:grid-cols-[210px_1fr]">
            <Link href={`/category/${c.slug}`} className="card relative block min-h-44 overflow-hidden bg-tile" tabIndex={-1} aria-hidden><Image src={c.image || studio(c.art)} alt="" fill sizes="(min-width:640px) 210px, 100vw" className="shot object-cover" /></Link>
            <div className="p-4 sm:p-5"><h2 className="text-lg"><Link href={`/category/${c.slug}`} className="hover:text-link">{c.name}</Link></h2>
              <ul className="mt-2 grid grid-cols-2 gap-x-5 text-[length:var(--body)]">{c.children.map((x) => <li key={x.slug}><Link href={`/category/${x.slug}`} className="flex min-h-9 items-center justify-between gap-2 text-muted hover:text-link">{x.name}<span className="num text-[13px]">{x.count || ""}</span></Link></li>)}</ul></div>
          </section>
        ))}
      </div>
    </div>
  );
}
