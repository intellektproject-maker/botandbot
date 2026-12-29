import type { Metadata } from "next";
import Link from "next/link";
import { PostTile } from "@/components/content/article";
import { Pager } from "@/components/shop/pager";
import { Crumbs, Empty, Heading } from "@/components/ui/bits";
import { cn } from "@/lib/format";
import { get } from "@/lib/server";
import type { Page as P, PostCard } from "@/lib/types";

export const metadata: Metadata = { title: "Guides and tutorials", description: "Short, practical guides to choosing parts and building robots.", alternates: { canonical: "/guides" } };
const KINDS = [["", "All"], ["guide", "Guides"], ["tutorial", "Tutorials"], ["blog", "Blog"]];
export default async function Page({ searchParams }: { searchParams: Promise<{ kind?: string; page?: string }> }) {
  const s = await searchParams, kind = KINDS.some(([k]) => k === s.kind) ? s.kind! : "", d = await get<P<PostCard>>(`/posts?page=${Math.max(1, Number(s.page) || 1)}${kind ? `&kind=${kind}` : ""}`, 60);
  return <div className="wrap pb-10"><Crumbs items={[{ name: "Guides" }]} /><Heading as="h1" title="Learn by building" sub="Practical guides to choosing parts, wiring them safely and getting your robot moving." /><nav aria-label="Type" className="mb-7 flex flex-wrap gap-2">{KINDS.map(([k, n]) => <Link key={k} href={k ? `/guides?kind=${k}` : "/guides"} aria-current={kind === k ? "page" : undefined} className={cn("inline-flex min-h-10 items-center rounded-full border px-4 font-semibold", kind === k ? "border-brand bg-brand text-white" : "hover:border-ink")}>{n}</Link>)}</nav>{d.items.length ? <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{d.items.map((p) => <li key={p.slug}><PostTile p={p} /></li>)}</ul> : <Empty title="Nothing here yet" />}<Pager page={d.page} pages={d.pages} path={kind ? `/guides?kind=${kind}` : "/guides"} /></div>;
}
