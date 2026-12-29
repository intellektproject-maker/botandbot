import type { Metadata } from "next";
import Link from "next/link";
import { Prose } from "@/components/content/article";
import { Crumbs } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { day, jsonLd, titleCase } from "@/lib/format";
import { get, getStore, SITE } from "@/lib/server";
import type { PostCard } from "@/lib/types";

type Props = { params: Promise<{ slug: string }> }; type Post = PostCard & { body: string; updated_at: string };
const load = async (p: Props) => get<Post>(`/posts/${encodeURIComponent((await p.params).slug)}`, 60);
export async function generateMetadata(props: Props): Promise<Metadata> { const p = await load(props); return { title: p.title, description: p.excerpt, alternates: { canonical: `/guides/${p.slug}` }, openGraph: { type: "article", title: p.title, description: p.excerpt, publishedTime: p.published_at, modifiedTime: p.updated_at, images: p.cover_url ? [p.cover_url] : undefined } }; }
export default async function Page(props: Props) {
  const [p, store] = await Promise.all([load(props), getStore()]);
  return <article className="wrap max-w-3xl pb-10"><script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd({ "@context": "https://schema.org", "@type": "Article", headline: p.title, description: p.excerpt, datePublished: p.published_at, dateModified: p.updated_at, author: { "@type": "Organization", name: p.author || store.branding.name }, publisher: { "@type": "Organization", name: store.branding.name }, mainEntityOfPage: `${SITE}/guides/${p.slug}`, ...(p.cover_url ? { image: p.cover_url.startsWith("http") ? p.cover_url : SITE + p.cover_url } : {}) }) }} /><Crumbs items={[{ name: "Guides", href: "/guides" }, { name: p.title }]} /><p className="font-semibold text-link">{titleCase(p.kind)}</p><h1 className="mt-1 text-4xl sm:text-5xl">{p.title}</h1><p className="mt-4 text-lg text-muted">{p.excerpt}</p><p className="mt-3 text-sm text-muted">{p.author && `${p.author}, `}{day(p.published_at)}</p>{p.cover_url && <img src={p.cover_url} alt="" className="mt-8 w-full rounded-xl" />}<Prose html={p.body} className="mt-8" /><aside className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-xl bg-tile p-6"><p className="text-lg font-semibold">Ready to build something?</p><Button asChild><Link href="/project-builder">Plan a project</Link></Button></aside></article>;
}
