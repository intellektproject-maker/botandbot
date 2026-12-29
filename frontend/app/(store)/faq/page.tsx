import type { Metadata } from "next";
import Link from "next/link";
import { Prose } from "@/components/content/article";
import { Crumbs, Heading } from "@/components/ui/bits";
import { jsonLd, titleCase } from "@/lib/format";
import { get } from "@/lib/server";

export const metadata: Metadata = { title: "Common questions", description: "Orders, payment, delivery, returns and GST invoices.", alternates: { canonical: "/faq" } };
type Faq = { question: string; answer: string; category: string };
export default async function Page() {
  const all = await get<Faq[]>("/faqs", 60), groups = [...new Set(all.map((f) => f.category))];
  return <div className="wrap max-w-3xl pb-10"><script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd({ "@context": "https://schema.org", "@type": "FAQPage", mainEntity: all.map((f) => ({ "@type": "Question", name: f.question, acceptedAnswer: { "@type": "Answer", text: f.answer.replace(/<[^>]+>/g, " ") } })) }) }} /><Crumbs items={[{ name: "FAQ" }]} /><Heading as="h1" title="Common questions" />{groups.map((g) => <section key={g} className="mb-10"><h2 className="mb-3 text-xl">{titleCase(g)}</h2><div className="divide-y rounded-lg border">{all.filter((f) => f.category === g).map((f) => <details key={f.question} className="group px-5"><summary className="flex min-h-14 cursor-pointer items-center justify-between gap-4 py-3 font-semibold">{f.question}<span aria-hidden className="text-2xl font-normal text-link transition-transform duration-300 group-open:rotate-45">+</span></summary><Prose html={f.answer} className="pb-5" /></details>)}</div></section>)}<p className="text-muted">Something else? <Link href="/support" className="link">Ask our team</Link>.</p></div>;
}
