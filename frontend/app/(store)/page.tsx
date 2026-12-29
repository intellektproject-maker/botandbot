import { ArrowRight, MapPin, PackageCheck, ReceiptIndianRupee, ShieldCheck } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { Suspense } from "react";
import { studio } from "@/components/art";
import { PostTile } from "@/components/content/article";
import { Hero } from "@/components/home/hero";
import { IdeaBar } from "@/components/home/idea-bar";
import { OrderLine } from "@/components/home/order-line";
import { RobotExplorer } from "@/components/home/robot-explorer";
import { RecentlyViewed } from "@/components/shop/extras";
import { ProjectCard } from "@/components/shop/project-card";
import { Shelf, TabbedShelf } from "@/components/shop/shelf";
import { Heading } from "@/components/ui/bits";
import { buttonStyles } from "@/components/ui/button";
import { plural } from "@/lib/format";
import { get, getStore } from "@/lib/server";
import type { Home, Product, Store } from "@/lib/types";

export const metadata = { alternates: { canonical: "/" } };

function Service({ s }: { s: Store }) {
  const items = [
    { icon: ReceiptIndianRupee, title: "GST invoice", text: "With every order" },
    { icon: ShieldCheck, title: "Secure payment", text: "UPI, cards and net banking" },
    { icon: MapPin, title: "Delivery across India", text: "Check your PIN code first" },
    { icon: PackageCheck, title: s.return_window_days ? `${s.return_window_days}-day returns` : "Easy support", text: "Read the policy", href: "/cancellation-refund-policy" },
  ];
  return (
    <section aria-label="How we sell" className="wrap pt-3 sm:pt-4">
      <ul className="panel grid grid-cols-2 lg:grid-cols-4 lg:divide-x">
        {items.map((i) => <li key={i.title} className="flex items-center gap-3 px-3 py-3.5 sm:px-6 sm:py-5"><i.icon className="size-6 shrink-0 text-brand dark:text-link sm:size-7" strokeWidth={1.6} aria-hidden /><span className="min-w-0 leading-snug"><span className="block text-sm font-semibold sm:text-[length:var(--body)]">{i.title}</span><span className="block text-[13px] text-muted sm:text-sm">{i.href ? <Link href={i.href} className="underline underline-offset-2 hover:text-ink">{i.text}</Link> : i.text}</span></span></li>)}
      </ul>
    </section>
  );
}

function Categories({ s }: { s: Store }) {
  return (
    <section className="wrap py-10 sm:py-12">
      <Heading title="Shop by category" href="/categories" cta="All categories" />
      <ul className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {s.categories.map((c) => (
          <li key={c.slug}><Link href={`/category/${c.slug}`} className="card group panel block h-full overflow-hidden transition-shadow duration-300 hover:shadow-lift">
            <span className="relative block aspect-[4/3] overflow-hidden bg-tile lg:aspect-[16/10]"><Image src={c.image || studio(c.art)} alt="" fill sizes="(min-width:1024px) 330px, 48vw" className="shot object-cover" /></span>
            <span className="flex items-center justify-between gap-2 px-3 py-3 sm:px-4 sm:py-3.5"><span className="min-w-0"><span className="block text-[length:var(--body)] font-semibold leading-snug sm:text-base">{c.name}</span>{c.count > 0 && <span className="num text-[13px] text-muted">{plural(c.count, "product")}</span>}</span><ArrowRight className="size-4.5 shrink-0 text-muted transition group-hover:translate-x-0.5 group-hover:text-link" aria-hidden /></span>
          </Link></li>
        ))}
      </ul>
    </section>
  );
}

function Projects({ home }: { home: Home }) {
  if (!home.projects.length) return null;
  const [first, ...rest] = home.projects;
  return (
    <section className="wrap reveal py-10 sm:py-12">
      <Heading title="Shop by project" sub="Every project lists its parts, checks them against each other and shows the wiring." href="/projects" cta="All projects" />
      <div className="grid gap-3 sm:gap-4 md:grid-cols-2 lg:grid-cols-4"><div className="md:col-span-2 md:row-span-2"><ProjectCard p={first} big /></div>{rest.slice(0, 4).map((p) => <ProjectCard key={p.slug} p={p} />)}</div>
    </section>
  );
}

function Business({ s }: { s: Store }) {
  const panel = (image: string, title: string, text: string, href: string, cta: string, more: [string, string], dark: boolean) => (
    <div className={`relative isolate flex min-h-[300px] flex-col justify-end overflow-hidden rounded-lg p-6 sm:min-h-[340px] sm:p-9 ${dark ? "bg-navy" : "bg-[#16233c]"} text-white`}>
      {image && <Image src={image} alt="" fill sizes="(min-width:1024px) 680px, 100vw" className="-z-20 object-cover" />}
      <span aria-hidden className="absolute inset-0 -z-10 bg-linear-to-t from-[#070d19]/95 via-[#070d19]/70 to-[#070d19]/15" />
      <h2 className="max-w-md text-2xl sm:text-3xl">{title}</h2><p className="mt-2 max-w-md text-white/85">{text}</p>
      <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3"><Link href={href} className={buttonStyles({ variant: "light" })}>{cta}</Link><Link href={more[1]} className="font-semibold underline-offset-4 hover:underline">{more[0]}</Link></div>
    </div>
  );
  return (
    <section className="wrap grid gap-3 py-8 sm:gap-4 lg:grid-cols-2">
      {panel(s.home.bulk_image, "For colleges, labs and companies", "Bulk prices, purchase orders and GST invoices, with one person to talk to.", "/bulk-orders", "Ask for a bulk price", ["Request a quotation", "/request-quote"], true)}
      {panel(s.home.builder_image, "Have a parts list already?", "Paste or upload your bill of materials. We match each line to stock and price it for you.", "/bom", "Match my parts list", ["Ask the assistant", "/assistant"], false)}
    </section>
  );
}

export default async function HomePage() {
  const [s, home] = await Promise.all([getStore(), get<Home>("/home")]);
  const robot = home.kits.find((k) => k.art === "robot") ?? home.kits[0], kit = robot && (await get<Product>(`/products/${robot.slug}`).catch(() => null)); // the kit our 3D robot shows
  const tab = (key: string, title: string, href: string, items: Home["deals"]) => (s.home.sections.includes(key) ? [{ title, href, items }] : []);
  const blocks: Record<string, React.ReactNode> = {
    hero: <><h1 className="sr-only">{s.branding.name}: {s.branding.tagline}</h1><Hero banners={home.banners} /><Service s={s} /></>,
    categories: <Categories s={s} />,
    best_sellers: <TabbedShelf tabs={[...tab("best_sellers", "Best sellers", "/best-sellers", home.best_sellers), ...tab("new_arrivals", "New arrivals", "/new-arrivals", home.new_arrivals), ...tab("deals", "On offer", "/offers", home.deals)]} />,
    projects: <><IdeaBar /><Projects home={home} /><OrderLine /></>,
    deals: <Business s={s} />,
    kits: <>{kit && <RobotExplorer kit={kit} />}{!(kit && home.kits.length === 1) && <Shelf title="Robotics kits" href="/kits" items={home.kits} />}</>,
    new_arrivals: s.home.sections.includes("best_sellers") ? null : <Shelf title="New arrivals" href="/new-arrivals" items={home.new_arrivals} />, // otherwise a tab beside the best sellers
    brands: home.brands.length > 2 && (
      <section className="wrap reveal py-8 sm:py-10"><Heading title="Brands" href="/brands" cta="All brands" /><ul className="panel -mb-px flex flex-wrap overflow-hidden">{home.brands.map((b) => <li key={b.slug} className="-mb-px -mr-px min-w-1/2 flex-1 border-b border-r sm:min-w-[190px]"><Link href={`/brands/${b.slug}`} className="display flex h-20 items-center justify-center px-4 text-center text-lg text-muted transition hover:bg-surface hover:text-ink">{b.logo_url ? <Image src={b.logo_url} alt={b.name} width={120} height={40} className="max-h-9 w-auto object-contain" /> : b.name}</Link></li>)}</ul></section>
    ),
    guides: home.posts.length > 0 && (
      <section className="wrap reveal py-8 sm:py-10"><Heading title="Guides from the workbench" href="/guides" cta="All guides" /><ul className="grid gap-3 sm:gap-4 md:grid-cols-3">{home.posts.map((p) => <li key={p.slug}><PostTile p={p} /></li>)}</ul></section>
    ),
  };
  return <>{s.home.sections.map((k) => <div key={k}><Suspense>{blocks[k]}</Suspense></div>)}<Suspense><RecentlyViewed /></Suspense></>;
}
