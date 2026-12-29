import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { studio } from "@/components/art";
import { ListingPage } from "@/components/shop/listing-page";
import { jsonLd } from "@/lib/format";
import type { Search } from "@/lib/listing";
import { get, getStore, SITE } from "@/lib/server";
import type { Crumb } from "@/lib/types";

type Category = { name: string; slug: string; description: string; art: string; seo_title: string; seo_description: string; breadcrumb: Crumb[]; children: (Crumb & { art: string; image: string | null })[] };
type Props = { params: Promise<{ slug: string }>; searchParams: Search };
const load = (slug: string) => get<Category>(`/categories/${encodeURIComponent(slug)}`, 60);

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const c = await load((await params).slug), filtered = Object.keys(await searchParams).some((k) => k !== "page");
  return { title: c.seo_title || `${c.name} price in India`, description: c.seo_description || c.description || `Buy ${c.name.toLowerCase()} online with GST invoice and delivery across India.`, alternates: { canonical: `/category/${c.slug}` }, robots: filtered ? { index: false, follow: true } : undefined };
}

export default async function Page({ params, searchParams }: Props) {
  const [c, store] = await Promise.all([load((await params).slug), getStore()]), picture = store.categories.find((x) => x.slug === c.slug)?.image;
  const crumbs = c.breadcrumb.map((b) => ({ name: b.name, href: `/category/${b.slug}` }));
  const ld = { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [{ name: "Home", href: "" }, ...crumbs].map((b, i) => ({ "@type": "ListItem", position: i + 1, name: b.name, item: SITE + b.href })) };
  return (
    <>
      <script suppressHydrationWarning type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(ld) }} />
      <ListingPage header={`wide-${c.slug}`} picture={picture} title={c.name} sub={c.description} searchParams={searchParams} fixed={{ category: c.slug }} crumbs={crumbs} emptyText="We have not added products here yet. Ask us for the part you need.">
        {c.children.length > 0 && (
          <ul className="no-bar -mx-4 mb-8 flex gap-3 overflow-x-auto px-4 pb-1">
            {c.children.map((x) => <li key={x.slug} className="w-32 shrink-0 sm:w-36"><Link href={`/category/${x.slug}`} className="card group panel flex h-full flex-col overflow-hidden transition hover:border-ink/25 hover:shadow-lift"><span className="relative block aspect-[5/4] overflow-hidden bg-tile"><Image src={x.image || studio(x.art)} alt="" fill sizes="150px" className={x.image ? "shot object-cover" : "shot object-contain p-1"} /></span><span className="px-2.5 py-2 text-sm font-medium leading-snug group-hover:text-link">{x.name}</span></Link></li>)}
          </ul>
        )}
      </ListingPage>
    </>
  );
}
