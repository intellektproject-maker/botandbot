import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Prose } from "@/components/content/article";
import { Crumbs } from "@/components/ui/bits";
import { day } from "@/lib/format";
import { get } from "@/lib/server";

type Props = { params: Promise<{ page: string }> }; type P = { slug: string; title: string; body: string; seo_description: string; updated_at: string; needs_review: boolean };
const load = async (p: Props) => { const { page } = await p.params; if (!/^[a-z0-9-]{2,80}$/.test(page)) notFound(); return get<P>(`/pages/${page}`, 60); };
export async function generateMetadata(props: Props): Promise<Metadata> { const p = await load(props); return { title: p.title, description: p.seo_description, alternates: { canonical: `/${p.slug}` } }; }
export default async function Page(props: Props) { const p = await load(props); return <article className="wrap max-w-3xl pb-10"><Crumbs items={[{ name: p.title }]} /><h1 className="text-4xl">{p.title}</h1><p className="mt-2 text-sm text-muted">Last updated {day(p.updated_at)}</p><Prose html={p.body} className="mt-8" /></article>; }
