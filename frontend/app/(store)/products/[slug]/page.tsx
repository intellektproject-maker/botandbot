import { BadgeCheck, Cable, Download, FileCode2, FileText, PackageCheck, PackageOpen, ReceiptIndianRupee, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { BuyBox } from "@/components/shop/buy-box";
import { RecentlyViewed, Seen } from "@/components/shop/extras";
import { Gallery } from "@/components/shop/gallery";
import { KitBuilder } from "@/components/shop/kit-builder";
import { Bundle, CodeBlock, Explain, Questions, Reviews } from "@/components/shop/product-extras";
import { SectionNav, SideBuy } from "@/components/shop/product-nav";
import { Shelf } from "@/components/shop/shelf";
import { Stars } from "@/components/shop/bits";
import { Crumbs } from "@/components/ui/bits";
import { jsonLd } from "@/lib/format";
import { get, getStore, SITE } from "@/lib/server";
import type { Product } from "@/lib/types";

type Props = { params: Promise<{ slug: string }> };
const load = (slug: string) => get<Product>(`/products/${encodeURIComponent(slug)}`, 10);
const abs = (u: string) => (u.startsWith("http") ? u : SITE + u);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const p = await load((await params).slug), title = p.seo_title || `${p.name} price in India`, description = p.seo_description || p.short_description;
  return { title, description, alternates: { canonical: `/products/${p.slug}` }, openGraph: { title, description, url: `/products/${p.slug}`, images: p.images[0] ? [{ url: abs(p.images[0].url), alt: p.images[0].alt }] : undefined } };
}

/** Structured data uses only facts we hold. Missing facts stay out, and sample products are not advertised to search engines. */
function structured(p: Product, seller: string) {
  const crumbs = [{ name: "Home", path: "" }, ...p.breadcrumb.map((c) => ({ name: c.name, path: `/category/${c.slug}` })), { name: p.name, path: `/products/${p.slug}` }];
  const list = { "@type": "BreadcrumbList", itemListElement: crumbs.map((c, i) => ({ "@type": "ListItem", position: i + 1, name: c.name, item: SITE + c.path })) };
  if (p.is_demo) return { "@context": "https://schema.org", "@graph": [list] };
  return {
    "@context": "https://schema.org", "@graph": [list, {
      "@type": "Product", name: p.name, sku: p.sku, ...(p.model_number ? { mpn: p.model_number } : {}), description: p.short_description, ...(p.brand ? { brand: { "@type": "Brand", name: p.brand } } : {}), ...(p.images.length ? { image: p.images.map((i) => abs(i.url)) } : {}),
      ...(p.rating_count ? { aggregateRating: { "@type": "AggregateRating", ratingValue: Number(p.rating), reviewCount: p.rating_count } } : {}),
      offers: { "@type": "Offer", url: `${SITE}/products/${p.slug}`, priceCurrency: "INR", price: p.price, itemCondition: "https://schema.org/NewCondition", availability: `https://schema.org/${p.in_stock ? "InStock" : "OutOfStock"}`, seller: { "@type": "Organization", name: seller } },
    }],
  };
}
const video = (u: string | null) => /(?:youtu\.be\/|v=|embed\/)([\w-]{11})/.exec(u ?? "")?.[1];

export default async function ProductPage({ params }: Props) {
  const [p, store] = await Promise.all([load((await params).slug), getStore()]);
  const unit = (x: Product["specs"][number]) => `${x.value}${x.unit ? ` ${x.unit}` : ""}`, groups = [...new Set(p.specs.map((x) => x.group))];
  const tables: [string, [string, string][]][] = ([
    ["General", [["Brand", p.brand ?? ""], ["Model", p.model_number], ["Voltage", p.voltage], ["Current", p.current], ["Power", p.power_rating], ["Works with", p.compatibility], ["Size", p.dimensions], ["Weight", p.weight], ["Material", p.material]]],
    ...groups.map((g): [string, [string, string][]] => [g || "Details", p.specs.filter((x) => x.group === g).map((x) => [x.label, unit(x)])]),
    ["Origin and tax", [["Warranty", p.warranty], ["Net quantity", p.net_quantity], ["Manufacturer", p.manufacturer], ["Importer", p.importer], ["Country of origin", p.country_of_origin], ["HSN code", p.hsn_code]]],
  ] as [string, [string, string][]][]).map(([g, rows]): [string, [string, string][]] => [g, rows.filter(([, v]) => v)]).filter(([, rows]) => rows.length);
  const promises = [
    { icon: ReceiptIndianRupee, text: "GST invoice with every order" }, { icon: ShieldCheck, text: "Paid through Razorpay. We never see your card" },
    ...(store.return_window_days ? [{ icon: PackageCheck, text: `Return within ${store.return_window_days} days`, href: "/cancellation-refund-policy" }] : []), ...(p.warranty ? [{ icon: BadgeCheck, text: `Warranty: ${p.warranty}`, href: "/warranty-policy" }] : []),
  ];
  const yt = video(p.video_url), diagrams = p.documents.filter((d) => d.kind === "circuit"), files = p.documents.filter((d) => d.kind !== "circuit");
  const head = (
    <div className="mb-5">
      {p.brand && (p.brand_slug ? <Link href={`/brands/${p.brand_slug}`} className="link text-sm">{p.brand}</Link> : <span className="text-sm text-muted">{p.brand}</span>)}
      <h1 className="mt-1 text-[1.75rem] sm:text-4xl">{p.name}</h1>
      <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted"><span>SKU <span className="font-mono text-ink">{p.sku}</span></span>{p.model_number && <span>Model <span className="font-mono text-ink">{p.model_number}</span></span>}{p.rating_count > 0 && <a href="#reviews"><Stars value={p.rating} count={p.rating_count} /></a>}</div>
      {p.short_description && <p className="mt-4 text-[1.0625rem] text-muted">{p.short_description}</p>}
    </div>
  );
  const sections: [string, string, React.ReactNode][] = [
    ["about", p.kit ? "About this kit" : "About this part", p.description && <><div className="prose-shop" dangerouslySetInnerHTML={{ __html: p.description }} />{yt && <iframe src={`https://www.youtube-nocookie.com/embed/${yt}`} title={`Video about ${p.name}`} loading="lazy" allowFullScreen className="mt-6 aspect-video w-full max-w-2xl rounded-lg" />}{p.ai_available && <div className="mt-6 max-w-2xl"><Explain p={p} /></div>}</>],
    ["specs", "Specifications", tables.length > 0 && <div className="space-y-6">{tables.map(([g, rows]) => <div key={g}><h3 className="mb-2 text-base">{g}</h3><dl className="panel overflow-hidden">{rows.map(([k, v]) => <div key={k} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-4 px-4 py-2.5 odd:bg-surface"><dt className="text-muted">{k}</dt><dd className="font-medium">{v}</dd></div>)}</dl></div>)}</div>],
    ["box", "In the box", p.package_contents.length > 0 && !p.kit && <ul className="space-y-2">{p.package_contents.map((x) => <li key={x} className="flex items-center gap-3"><PackageOpen className="size-5 text-link" aria-hidden />{x}</li>)}</ul>],
    ["pins", "Pins and wiring", (p.pin_configuration.length > 0 || diagrams.length > 0) && <div className="space-y-5">{p.pin_configuration.length > 0 && <table className="w-full text-left"><thead><tr className="border-b text-sm text-muted"><th scope="col" className="py-2 pr-6 font-semibold">Pin</th><th scope="col" className="py-2 font-semibold">What it does</th></tr></thead><tbody>{p.pin_configuration.map((x) => <tr key={x.pin} className="border-b"><th scope="row" className="whitespace-nowrap py-2.5 pr-6 font-mono text-sm font-semibold">{x.pin}</th><td className="py-2.5">{x.use}</td></tr>)}</tbody></table>}{diagrams.map((d) => <a key={d.url} href={d.url} target="_blank" rel="noreferrer" className="link flex items-center gap-2"><Cable className="size-5" aria-hidden />{d.title || "Circuit diagram"}</a>)}</div>],
    ["code", "Sample code", p.sample_code && <CodeBlock code={p.sample_code} />],
    ["files", "Datasheets and manuals", files.length > 0 && <ul className="grid gap-3 sm:grid-cols-2">{files.map((d) => <li key={d.url}><a href={d.url} target="_blank" rel="noreferrer" className="panel group flex min-h-14 items-center gap-3 px-4 transition hover:border-ink/30">{d.kind === "code" ? <FileCode2 className="size-5 text-link" aria-hidden /> : <FileText className="size-5 text-link" aria-hidden />}<span className="flex-1 font-medium group-hover:text-link">{d.title}</span><Download className="size-4 text-muted" aria-hidden /></a></li>)}</ul>],
    ["reviews", "Reviews", <Reviews key="r" p={p} />],
    ["questions", "Questions", <Questions key="q" p={p} />],
  ];
  const live = sections.filter((s) => s[2]);
  const assurance = <ul className="mt-6 grid gap-x-6 gap-y-3 border-t pt-5 text-sm sm:grid-cols-2">{promises.map((x) => <li key={x.text} className="flex items-center gap-3"><x.icon className="size-5 shrink-0 text-brand dark:text-link" strokeWidth={1.7} aria-hidden />{"href" in x && x.href ? <Link href={x.href} className="underline-offset-4 hover:underline">{x.text}</Link> : x.text}</li>)}</ul>;
  return (
    <>
      <script suppressHydrationWarning type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd(structured(p, store.seller.legal_name)) }} />
      <Seen id={p.id} />
      <div className="wrap">
        <Crumbs items={[...p.breadcrumb.map((c) => ({ name: c.name, href: `/category/${c.slug}` })), { name: p.name }]} />
        <div data-fly-root className="grid gap-8 pb-12 lg:grid-cols-[minmax(0,1.08fr)_minmax(0,1fr)] lg:gap-12">
          <div className="lg:sticky lg:top-36 lg:col-start-1 lg:row-start-1 lg:self-start"><Gallery p={p} /></div>
          {p.kit ? <KitBuilder p={p} after={assurance}>{head}</KitBuilder> : <div className="lg:col-start-2 lg:row-start-1">{head}<BuyBox p={p} />{assurance}</div>}
        </div>
      </div>
      <Bundle p={p} />
      <div className="wrap">
        <SectionNav items={live.map(([id, name]) => [id, name])} />
        <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0">{live.map(([id, name, body]) => <section key={id} id={id} className="scroll-mt-44 border-b py-10 last:border-0"><h2 className="mb-5 text-2xl">{name}</h2>{body}</section>)}</div>
          <div className="pt-10"><SideBuy p={p} /></div>
        </div>
      </div>
      <Shelf title="Accessories that fit" items={p.accessories} />
      {!p.in_stock && <Shelf title="In stock instead" items={p.replacements.filter((x) => x.in_stock)} />}
      <Shelf title="Similar parts" items={p.related} />
      <RecentlyViewed except={p.id} />
    </>
  );
}
