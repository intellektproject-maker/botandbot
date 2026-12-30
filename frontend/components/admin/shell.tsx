"use client";
import { BadgePercent, BarChart3, Bot, Boxes, ClipboardList, ExternalLink, FileText, FolderTree, Images, LayoutDashboard, LifeBuoy, LockKeyhole, LogOut, Mail, Menu, MessageSquareQuote, Package, PackagePlus, Percent, ReceiptText, RotateCcw, Rocket, ScrollText, Search, Settings, ShieldCheck, ShoppingBag, Star, Truck, Users, WalletCards, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Mark } from "@/components/art";
import { TwoStep } from "@/components/account/security";
import { signOut } from "@/components/account/shell";
import { ThemeToggle } from "@/components/shop/header";
import { useShop } from "@/components/shop/provider";
import { Empty, Skeleton } from "@/components/ui/bits";
import { buttonStyles } from "@/components/ui/button";
import { cn } from "@/lib/format";

type Item = { href: string; name: string; icon: typeof Package; perm?: string | string[]; also?: string[] };
/** Grouped by the job people come to do. Links a role may not open are left out, and the API refuses them anyway. */
export const NAV: { group: string; items: Item[] }[] = [
  { group: "", items: [{ href: "/admin", name: "Dashboard", icon: LayoutDashboard, perm: "reports.view" }, { href: "/admin/setup", name: "Launch checklist", icon: Rocket }] },
  { group: "Sales", items: [
    { href: "/admin/orders", name: "Orders", icon: ShoppingBag, perm: "orders.view" }, { href: "/admin/shipments", name: "Shipments", icon: Truck, perm: "shipments.manage" }, { href: "/admin/returns", name: "Returns", icon: RotateCcw, perm: "orders.manage" },
    { href: "/admin/quotations", name: "Quotations", icon: MessageSquareQuote, perm: "quotes.manage" }, { href: "/admin/payments", name: "Payments and refunds", icon: WalletCards, perm: "payments.view" }, { href: "/admin/invoices", name: "GST invoices", icon: ReceiptText, perm: "invoices.manage" }] },
  { group: "Catalogue", items: [
    { href: "/admin/products", name: "Products", icon: Package, perm: ["products.manage", "inventory.manage", "quotes.manage"] }, { href: "/admin/r/categories", name: "Categories", icon: FolderTree, perm: "products.manage", also: ["/admin/r/brands", "/admin/r/collections", "/admin/r/tags", "/admin/r/spec-definitions", "/admin/r/synonyms"] },
    { href: "/admin/images", name: "Pictures", icon: Images, perm: ["content.manage", "products.manage", "marketing.manage"] }] },
  { group: "Stock", items: [{ href: "/admin/inventory", name: "Inventory", icon: Boxes, perm: "inventory.manage", also: ["/admin/r/warehouses"] }, { href: "/admin/purchase-orders", name: "Purchase orders", icon: PackagePlus, perm: "inventory.manage", also: ["/admin/r/suppliers"] }] },
  { group: "Customers", items: [{ href: "/admin/customers", name: "Customers", icon: Users, perm: "customers.view" }, { href: "/admin/tickets", name: "Support tickets", icon: LifeBuoy, perm: "support.manage" }, { href: "/admin/reviews", name: "Reviews and questions", icon: Star, perm: "reviews.moderate" }] },
  { group: "Marketing", items: [{ href: "/admin/r/coupons", name: "Coupons and sales", icon: BadgePercent, perm: "marketing.manage", also: ["/admin/r/promotions"] }, { href: "/admin/campaigns", name: "Email campaigns", icon: Mail, perm: "marketing.manage" }, { href: "/admin/r/banners", name: "Banners", icon: Images, perm: "marketing.manage" }] },
  { group: "Content", items: [{ href: "/admin/r/pages", name: "Pages and policies", icon: FileText, perm: "content.manage", also: ["/admin/r/faqs"] }, { href: "/admin/r/posts", name: "Blogs and tutorials", icon: ScrollText, perm: "content.manage" }, { href: "/admin/r/projects", name: "Project templates", icon: ClipboardList, perm: "content.manage" }, { href: "/admin/ai", name: "AI tools", icon: Bot, perm: "ai.use", also: ["/admin/r/knowledge"] }] },
  { group: "Manage", items: [
    { href: "/admin/reports", name: "Reports", icon: BarChart3, perm: "reports.view" }, { href: "/admin/r/tax-classes", name: "GST and delivery rates", icon: Percent, perm: "settings.manage", also: ["/admin/r/shipping-rules", "/admin/r/shipping-restrictions"] },
    { href: "/admin/staff", name: "Staff and roles", icon: ShieldCheck, perm: "staff.manage" }, { href: "/admin/audit", name: "Audit log", icon: ScrollText, perm: ["audit.view", "support.manage"] }, { href: "/admin/security", name: "Security", icon: LockKeyhole, perm: "audit.view" }, { href: "/admin/settings", name: "Settings", icon: Settings, perm: "settings.manage" }] },
];
export const useCan = () => { const { me } = useShop(); return (p?: string | string[]) => !p || (Array.isArray(p) ? p : [p]).some((x) => me?.permissions.includes(x)); };

export function AdminShell({ children }: { children: React.ReactNode }) {
  const { me, store } = useShop(), can = useCan(), path = usePathname(), router = useRouter(), [open, setOpen] = useState(false), [q, setQ] = useState("");
  useEffect(() => { if (me === null) router.replace(`/login?next=${encodeURIComponent(path)}`); }, [me, path, router]);
  useEffect(() => { setOpen(false); }, [path]); // eslint-disable-line react-hooks/set-state-in-effect
  if (me && !me.is_staff) return <div className="pt-20"><Empty title="This area is for store staff" action={<Link href="/" className={buttonStyles()}>Back to the store</Link>}>Your account does not have staff access. Ask an owner to add you.</Empty></div>;
  if (me?.two_step_needed) return <main id="main" className="grid min-h-dvh place-items-center bg-surface p-4"><div className="w-full max-w-lg space-y-4"><h1 className="text-2xl">Protect the admin first</h1><p className="text-muted">Everyone on the store team signs in with a password and a code from their phone. Set it up once. You need an authenticator app, such as Google Authenticator or Microsoft Authenticator.</p><TwoStep me={me} /><button type="button" onClick={signOut} className="link min-h-10">Sign out</button></div></main>;
  const on = (i: Item) => (i.href === "/admin" ? path === i.href : path.startsWith(i.href) || i.also?.some((x) => path.startsWith(x)));
  const nav = (
    <nav aria-label="Admin" className="no-bar flex-1 overflow-y-auto px-3 pb-6">
      {NAV.map((g) => { const items = g.items.filter((i) => can(i.perm)); return items.length > 0 && <div key={g.group} className="mt-4 first:mt-1">{g.group && <p className="px-3 pb-1 text-[13px] text-white/55">{g.group}</p>}<ul>{items.map((i) => <li key={i.href}><Link href={i.href} aria-current={on(i) ? "page" : undefined} className={cn("flex min-h-10 items-center gap-3 rounded-md px-3 text-[length:var(--body)] text-white/80 transition-colors hover:bg-white/8 hover:text-white", on(i) && "bg-brand font-medium text-white hover:bg-brand")}><i.icon className="size-4.5 shrink-0" strokeWidth={1.8} aria-hidden />{i.name}</Link></li>)}</ul></div>; })}
    </nav>
  );
  return (
    <div className="min-h-dvh bg-surface lg:pl-60">
      <a href="#main" className="sr-only z-[60] rounded-md bg-brand px-4 py-3 font-semibold text-white focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>
      {open && <button type="button" aria-label="Close the menu" onClick={() => setOpen(false)} className="fixed inset-0 z-40 bg-navy/50 lg:hidden" />}
      <aside className={cn("no-print fixed inset-y-0 left-0 z-50 flex w-60 flex-col bg-navy text-white transition-transform lg:translate-x-0", open ? "translate-x-0" : "invisible -translate-x-full lg:visible")}>
        <div className="flex h-16 items-center gap-2 px-5 [--mark-hole:var(--navy)]"><Link href="/admin" className="display flex items-center gap-2 text-lg font-bold"><Mark className="size-7" />{store.branding.name}</Link><button type="button" onClick={() => setOpen(false)} aria-label="Close the menu" className="ml-auto grid size-10 place-items-center lg:hidden"><X className="size-5" /></button></div>
        {nav}
        <div className="border-t border-white/12 p-3"><Link href="/" className="flex min-h-10 items-center gap-3 rounded-md px-3 text-[length:var(--body)] text-white/80 hover:bg-white/8"><ExternalLink className="size-4.5" aria-hidden />View the store</Link><button type="button" onClick={signOut} className="flex min-h-10 w-full items-center gap-3 rounded-md px-3 text-[length:var(--body)] text-white/80 hover:bg-white/8"><LogOut className="size-4.5" aria-hidden />Sign out</button></div>
      </aside>
      <header className="no-print sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-bg px-4 sm:px-6">
        <button type="button" onClick={() => setOpen(true)} aria-label="Open the menu" className="-ml-2 grid size-11 place-items-center rounded-md hover:bg-tile lg:hidden"><Menu className="size-6" /></button>
        <form role="search" className="flex h-10 w-full min-w-0 max-w-md items-center rounded-md border bg-surface px-3 focus-within:border-link" onSubmit={(e) => { e.preventDefault(); const v = q.trim(); if (v) router.push(can("orders.view") && (/^\w{2,3}-?\d/.test(v) || v.includes("@") || /^\+?\d{8,}$/.test(v)) ? `/admin/orders?q=${encodeURIComponent(v)}` : `/admin/products?q=${encodeURIComponent(v)}`); }}>
          <Search className="size-4.5 text-muted" aria-hidden /><input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a product, order number or customer email" placeholder="Find a product, order or customer" className="h-full min-w-0 flex-1 bg-transparent px-2.5 outline-none placeholder:text-muted" />
        </form>
        <ThemeToggle className="ml-auto shrink-0 hover:bg-tile" />
        {me && <Link href="/account/security" className="hidden items-center gap-2.5 sm:flex"><span aria-hidden className="grid size-9 place-items-center rounded-md bg-tile font-semibold">{me.name.slice(0, 1).toUpperCase()}</span><span className="text-sm leading-tight"><span className="block font-semibold">{me.name}</span><span className="block text-muted">{me.totp_enabled ? "Two-step sign-in on" : "Turn on two-step sign-in"}</span></span></Link>}
      </header>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1320px] px-4 py-6 outline-none sm:px-6">{me ? children : <div className="space-y-4"><Skeleton className="h-10 w-60" /><Skeleton className="h-80" /></div>}</main>
    </div>
  );
}
