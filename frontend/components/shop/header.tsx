"use client";
import { ChevronDown, ChevronRight, Heart, House, LayoutGrid, Mail, Menu, MessageSquareText, Moon, Phone, Search, ShoppingCart, Sun, UserRound } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { Mark, studio } from "@/components/art";
import { Overlay } from "@/components/ui/overlay";
import { LANGUAGE_NAMES, type Key } from "@/lib/i18n";
import { cn, inr } from "@/lib/format";
import type { CategoryNode, Store } from "@/lib/types";
import { useShop } from "./provider";
import { SearchBox } from "./search-box";

const LINKS: { href: string; key: Key }[] = [{ href: "/kits", key: "kits" }, { href: "/projects", key: "projects" }, { href: "/project-builder", key: "builder" }, { href: "/new-arrivals", key: "fresh" }, { href: "/best-sellers", key: "best" }, { href: "/offers", key: "offers" }, { href: "/bom", key: "bom" }, { href: "/brands", key: "brands" }, { href: "/guides", key: "guides" }];

export function Logo({ store, light }: { store: Store; light?: boolean }) {
  const url = light ? store.branding.logo_dark_url || store.branding.logo_url : store.branding.logo_url;
  // eslint-disable-next-line @next/next/no-img-element
  if (url) return <img src={url} alt={store.branding.name} className="h-9 w-auto max-w-44 object-contain" />;
  const name = store.branding.name, own = name.toLowerCase() === "botandbot";
  return <span className={cn("display flex items-center gap-1.5 text-[23px] font-bold leading-none tracking-[-.03em]", light && "[--mark-hole:var(--navy)]")}><Mark className="size-8" />{own ? <span>bot<span className={light ? "text-[#7ea4ff]" : "text-brand dark:text-link"}>and</span>bot</span> : name}</span>;
}

export function ThemeToggle({ className }: { className?: string }) {
  const flip = () => { const dark = document.documentElement.classList.toggle("dark"); try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch { /* not available */ } };
  return <button type="button" onClick={flip} aria-label="Switch between light and dark" className={cn("grid size-9 place-items-center rounded-md transition hover:bg-white/12", className)}><Moon className="size-5 dark:hidden" /><Sun className="hidden size-5 dark:block" /></button>;
}

function CartButton({ children, className }: { children?: React.ReactNode; className?: string }) {
  const { cart, bump, setCartOpen, t } = useShop(), n = cart?.count ?? 0;
  return (
    <button type="button" data-cart-target onClick={() => setCartOpen(true)} aria-label={`${t("cart")}, ${n} ${n === 1 ? "item" : "items"}`} className={className}>
      <span key={bump} className={cn("relative", bump > 0 && "animate-pop")}><ShoppingCart className="size-5.5" aria-hidden />{n > 0 && <span className="num absolute -right-2.5 -top-2 grid h-5 min-w-5 place-items-center rounded-full bg-brand px-1 text-[11px] font-bold text-brand-ink">{n > 99 ? "99+" : n}</span>}</span>
      {children}
    </button>
  );
}

function MegaMenu({ tree, close }: { tree: CategoryNode[]; close: () => void }) {
  const [at, setAt] = useState(0), top = tree[at];
  return (
    <div className="absolute inset-x-0 top-full z-40 animate-drop border-b bg-bg shadow-lift">
      <div className="wrap grid grid-cols-[280px_1fr]">
        <ul className="border-r py-3 pr-3">
          {tree.map((c, i) => <li key={c.slug}><Link href={`/category/${c.slug}`} onClick={close} onPointerEnter={() => setAt(i)} onFocus={() => setAt(i)} className={cn("flex min-h-11 items-center gap-3 rounded-md px-3 font-medium", at === i && "bg-tile text-link")}>{c.name}<ChevronRight className={cn("ml-auto size-4", at === i ? "opacity-100" : "opacity-30")} aria-hidden /></Link></li>)}
        </ul>
        {top && (
          <div key={top.slug} className="grid animate-fade grid-cols-[1fr_300px] gap-8 py-5 pl-8">
            <div><div className="flex items-baseline gap-4"><p className="display text-xl">{top.name}</p><Link href={`/category/${top.slug}`} onClick={close} className="link num text-sm">Shop all {top.count}</Link></div>
              <ul className="mt-3 grid grid-cols-2 gap-x-6 xl:grid-cols-3">
                {top.children.map((c) => <li key={c.slug}><Link href={`/category/${c.slug}`} onClick={close} className="group/c flex min-h-12 items-center gap-3 rounded-md pr-2 hover:bg-surface hover:text-link"><span className="relative size-10 shrink-0 overflow-hidden rounded-sm bg-tile"><Image src={c.image || studio(c.art)} alt="" fill sizes="40px" className="object-contain p-0.5" /></span><span className="leading-tight">{c.name}</span></Link></li>)}
              </ul></div>
            <Link href={`/category/${top.slug}`} onClick={close} className="card relative block self-start overflow-hidden rounded-lg bg-tile"><span className="relative block aspect-[4/3]"><Image src={top.image || studio(top.art)} alt="" fill sizes="300px" className="shot object-cover" /></span></Link>
          </div>
        )}
      </div>
    </div>
  );
}

function Announcements({ items }: { items: Store["announcements"] }) {
  const [at, setAt] = useState(0), [hold, setHold] = useState(false);
  useEffect(() => { if (items.length < 2 || hold || matchMedia("(prefers-reduced-motion: reduce)").matches) return; const id = setInterval(() => setAt((n) => (n + 1) % items.length), 5000); return () => clearInterval(id); }, [items.length, hold]);
  const a = items[at];
  if (!a) return null;
  return <p key={at} onPointerEnter={() => setHold(true)} onPointerLeave={() => setHold(false)} onFocus={() => setHold(true)} onBlur={() => setHold(false)} className="min-w-0 flex-1 animate-fade truncate text-center">{a.link_url ? <Link href={a.link_url} className="underline-offset-4 hover:underline">{a.title}</Link> : a.title}</p>;
}

/** The thin bar above the header: how to reach a person, and the links people look for after they buy. */
function Utility() {
  const { store, t } = useShop(), { phone, email } = store.contact, a = "inline-flex min-h-6 items-center gap-1.5 text-white/85 hover:text-white";
  return (
    <div className="no-print bg-navy text-[13px] text-white">
      <div className="wrap flex h-10 items-center gap-5">
        <span className="hidden flex-1 items-center gap-5 lg:flex">{phone && <a href={`tel:${phone.replace(/\s/g, "")}`} className={a}><Phone className="size-3.5" aria-hidden />{phone}</a>}{email && <a href={`mailto:${email}`} className={a}><Mail className="size-3.5" aria-hidden />{email}</a>}</span>
        <Announcements items={store.announcements} />
        <nav aria-label="Service" className="hidden flex-1 items-center justify-end gap-5 lg:flex"><Link href="/track" className={a}>{t("track")}</Link><Link href="/bulk-orders" className={a}>{t("bulk")}</Link><Link href="/support" className={a}>{t("help")}</Link><ThemeToggle className="-mr-2" /></nav>
      </div>
    </div>
  );
}

export function Header() {
  const { store, t, me, lang, cart } = useShop(), path = usePathname(), [mega, setMega] = useState(false), [menu, setMenu] = useState(false), [seek, setSeek] = useState(false), nav = useRef<HTMLElement>(null);
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { setMega(false); setMenu(false); setSeek(false); }, [path]);
  useEffect(() => {
    if (!mega) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setMega(false); nav.current?.querySelector("button")?.focus(); } }, away = (e: PointerEvent) => { if (!nav.current?.contains(e.target as Node)) setMega(false); };
    addEventListener("keydown", key); addEventListener("pointerdown", away);
    return () => { removeEventListener("keydown", key); removeEventListener("pointerdown", away); };
  }, [mega]);
  const account = me ? (me.is_staff ? "/admin" : "/account") : "/login", action = "inline-flex h-11 items-center gap-2.5 rounded-md px-2.5 text-left transition hover:bg-tile";
  const two = (small: string, big: React.ReactNode) => <span className="hidden leading-tight xl:block"><span className="block text-xs text-muted">{small}</span><span className="num block text-sm font-semibold">{big}</span></span>;
  return (
    <>
      <a href="#main" className="sr-only z-[60] rounded-md bg-brand px-4 py-3 font-semibold text-white focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>
      <Utility />
      <header className="no-print sticky top-0 z-40 border-b bg-bg" style={{ viewTransitionName: "site-header" }}>
        <div className="wrap flex h-16 items-center gap-2 lg:h-[76px] lg:gap-10">
          <button type="button" onClick={() => setMenu(true)} aria-label={t("menu")} className="-ml-2 grid size-11 place-items-center rounded-md hover:bg-tile lg:hidden"><Menu className="size-6" /></button>
          <Link href="/" aria-label={`${store.branding.name} home`} className="shrink-0"><Logo store={store} /></Link>
          <Suspense><SearchBox className="hidden flex-1 lg:block" /></Suspense>
          <div className="ml-auto flex items-center gap-0.5 lg:-mr-2.5 lg:gap-1">
            <Link href={account} className={cn(action, "hidden sm:inline-flex")}><UserRound className="size-5.5" strokeWidth={1.8} aria-hidden />{two(me ? "Hello" : "Your account", me ? (me.is_staff ? "Store admin" : me.name.split(" ")[0]) : t("signIn"))}<span className="sr-only xl:hidden">{t("account")}</span></Link>
            <Link href="/wishlist" className={cn(action, "hidden sm:inline-flex")}><Heart className="size-5.5" strokeWidth={1.8} aria-hidden /><span className="sr-only">{t("wishlist")}</span></Link>
            <CartButton className={cn(action, "gap-4")}>{two(t("cart"), inr(cart?.totals?.items_total ?? "0"))}</CartButton>
          </div>
        </div>
        <div className="wrap pb-3 lg:hidden"><button type="button" onClick={() => setSeek(true)} className="flex h-11 w-full items-center gap-3 rounded-md border bg-surface px-3.5 text-left text-muted"><Search className="size-5" aria-hidden />{t("search")}</button></div>
        <nav ref={nav} aria-label="Shop" className="hidden border-t lg:block">
          <div className="wrap flex h-12 items-stretch">
            <button type="button" aria-expanded={mega} onClick={() => setMega((v) => !v)} className="inline-flex w-[232px] items-center gap-2.5 bg-brand px-4 font-semibold text-brand-ink transition hover:brightness-110"><LayoutGrid className="size-4.5" aria-hidden />{t("categories")}<ChevronDown className={cn("ml-auto size-4 transition", mega && "rotate-180")} aria-hidden /></button>
            <div className="flex min-w-0 flex-1 overflow-hidden pl-3">{LINKS.map((l) => { const on = path === l.href; return <Link key={l.href} href={l.href} aria-current={on ? "page" : undefined} className={cn("relative inline-flex shrink-0 items-center px-3 text-[15px] font-medium transition-colors hover:text-link", on && "text-link", ["/brands", "/guides"].includes(l.href) && "hidden xl:inline-flex")}>{t(l.key)}<span className={cn("absolute inset-x-3 bottom-0 h-0.5 origin-left scale-x-0 bg-brand transition-transform duration-300", on && "scale-x-100")} aria-hidden /></Link>; })}</div>
            <Link href="/assistant" className="inline-flex shrink-0 items-center gap-2 pl-4 font-semibold text-link hover:underline"><MessageSquareText className="size-4.5" aria-hidden />Ask the assistant</Link>
          </div>
          {mega && <MegaMenu tree={store.categories} close={() => setMega(false)} />}
        </nav>
      </header>

      <Overlay open={seek} onOpenChange={setSeek} title="Search" side="bottom" className="min-h-[70dvh]"><Suspense><SearchBox autoFocus onDone={() => setSeek(false)} /></Suspense></Overlay>
      <Overlay open={menu} onOpenChange={setMenu} title={t("menu")} side="right">
        <nav aria-label="Menu" className="space-y-6">
          <ul>{store.categories.map((c) => (
            <li key={c.slug} className="border-b"><details className="group"><summary className="flex min-h-14 list-none items-center gap-3 font-semibold [&::-webkit-details-marker]:hidden"><span className="relative size-11 overflow-hidden rounded-sm bg-tile"><Image src={c.image || studio(c.art)} alt="" fill sizes="44px" className="object-cover" /></span>{c.name}<ChevronDown className="ml-auto size-5 text-muted transition group-open:rotate-180" aria-hidden /></summary>
              <ul className="pb-3 pl-14"><li><Link href={`/category/${c.slug}`} className="link flex min-h-11 items-center">Shop all {c.name.toLowerCase()}</Link></li>{c.children.map((x) => <li key={x.slug}><Link href={`/category/${x.slug}`} className="flex min-h-11 items-center">{x.name}</Link></li>)}</ul></details></li>))}</ul>
          <ul className="grid grid-cols-2 gap-x-4">{[...LINKS.map((l) => [l.href, t(l.key)]), ["/bulk-orders", t("bulk")], ["/track", t("track")], ["/support", t("help")], [account, me ? t("account") : t("signIn")], ["/wishlist", t("wishlist")]].map(([href, name]) => <li key={href + name}><Link href={href} className="flex min-h-11 items-center font-medium">{name}</Link></li>)}</ul>
          <div className="flex items-center justify-between"><span className="text-muted">Light or dark</span><ThemeToggle className="hover:bg-tile" /></div>
          <LanguagePicker langs={store.localisation.languages} lang={lang} />
        </nav>
      </Overlay>
    </>
  );
}

export function LanguagePicker({ langs, lang }: { langs: string[]; lang: string }) {
  if (langs.length < 2) return null;
  return <label className="flex items-center justify-between gap-3 text-sm">Language<select value={lang} onChange={(e) => { document.cookie = `lang=${e.target.value}; path=/; max-age=31536000; samesite=lax`; location.reload(); }} className="h-10 rounded-md border bg-bg px-2 text-ink">{langs.map((l) => <option key={l} value={l}>{LANGUAGE_NAMES[l] ?? l}</option>)}</select></label>;
}

/** Thumb-reach navigation on phones. Hidden where a page has its own bottom bar. */
export function TabBar() {
  const { t, me } = useShop(), path = usePathname();
  if (/^\/(products\/|checkout|assistant)/.test(path)) return null;
  const item = "flex h-15 flex-1 flex-col items-center justify-center gap-1 text-[12px] font-semibold text-muted aria-[current=page]:text-link";
  const link = (href: string, Icon: typeof House, name: string) => <Link href={href} aria-current={path === href ? "page" : undefined} className={item}><Icon className="size-5.5" aria-hidden />{name}</Link>;
  return (
    <nav aria-label="Quick links" className="no-print fixed inset-x-0 bottom-0 z-30 flex border-t bg-bg/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden" style={{ viewTransitionName: "tab-bar" }}>
      {link("/", House, t("home"))}{link("/categories", LayoutGrid, "Shop")}{link("/assistant", MessageSquareText, t("assistant"))}{link(me ? "/account" : "/login", UserRound, t("account"))}<CartButton className={item}>{t("cart")}</CartButton>
    </nav>
  );
}
