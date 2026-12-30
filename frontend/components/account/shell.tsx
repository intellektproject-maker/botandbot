"use client";
import { Bell, FileText, Gift, Headset, Heart, House, Lock, LogOut, MapPin, Package, Quote, RotateCcw, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useShop } from "@/components/shop/provider";
import { Notice, Skeleton } from "@/components/ui/bits";
import { api, resetCsrf } from "@/lib/api";
import { cn } from "@/lib/format";

const NAV = [["/account", "Overview", House], ["/account/orders", "Orders", Package], ["/account/returns", "Returns and refunds", RotateCcw], ["/account/invoices", "Invoices", FileText], ["/account/addresses", "Addresses", MapPin], ["/wishlist", "Wishlist", Heart], ["/account/projects", "Saved projects", Sparkles], ["/account/quotations", "Quotations", Quote], ["/account/rewards", "Reward points", Gift], ["/account/support", "Support tickets", Headset], ["/account/notifications", "Notifications", Bell], ["/account/security", "Profile and security", ShieldCheck], ["/account/privacy", "Your data and privacy", Lock]] as const;

export async function signOut() { try { await api("POST", "/auth/logout"); } finally { resetCsrf(); window.location.assign("/"); } }

export function AccountShell({ children }: { children: React.ReactNode }) {
  const { me, store } = useShop(), path = usePathname(), router = useRouter();
  // Google sign-in always lands here. Send the person back to the page they came from.
  useEffect(() => { if (!me) return; try { const to = sessionStorage.getItem("next"); sessionStorage.removeItem("next"); if (to && /^\/(?!\/)/.test(to) && to !== "/account") router.replace(to); } catch { /* not available */ } }, [me, router]);
  useEffect(() => { if (me === null) router.replace(`/login?next=${encodeURIComponent(path)}`); }, [me, path, router]);
  const items = NAV.filter(([h]) => h !== "/account/rewards" || store.loyalty.enabled);
  return (
    <div className="wrap grid gap-8 pb-10 pt-6 grid-cols-[minmax(0,1fr)] lg:grid-cols-[250px_minmax(0,1fr)]">
      <nav aria-label="Account" className="no-bar -mx-4 overflow-x-auto border-b px-4 pb-3 lg:sticky lg:top-36 lg:mx-0 lg:self-start lg:overflow-visible lg:rounded-lg lg:border lg:p-3">
        {me && <div className="mb-3 hidden items-center gap-3 border-b px-2 pb-4 pt-1.5 lg:flex"><span aria-hidden className="grid size-10 shrink-0 place-items-center rounded-full bg-brand font-semibold text-brand-ink">{me.name.trim()[0]?.toUpperCase()}</span><span className="min-w-0"><b className="block truncate">{me.name}</b><span className="block truncate text-sm text-muted">{me.email}</span></span></div>}
        <ul className="flex gap-1 lg:flex-col">
          {items.map(([href, name, Icon]) => { const on = href === "/account" ? path === href : path.startsWith(href); return <li key={href}><Link href={href} aria-current={on ? "page" : undefined} className={cn("flex min-h-10 items-center gap-3 whitespace-nowrap rounded-md px-3.5 font-medium transition", on ? "bg-tile font-semibold text-link" : "text-muted hover:bg-surface hover:text-ink")}><Icon className="size-4.5" aria-hidden />{name}</Link></li>; })}
          <li><button type="button" onClick={signOut} className="flex min-h-10 w-full items-center gap-3 whitespace-nowrap rounded-md px-3.5 font-medium text-muted hover:bg-surface hover:text-ink"><LogOut className="size-4.5" aria-hidden />Sign out</button></li>
        </ul>
      </nav>
      <div className="min-w-0">{me ? <>{!me.email_verified && <Verify />}{children}</> : <div className="space-y-4"><Skeleton className="h-10 w-60" /><Skeleton className="h-64" /></div>}</div>
    </div>
  );
}
function Verify() {
  return <Notice tone="warn" className="mb-6">Confirm your email to see guest orders placed with it. <button type="button" className="link" onClick={(e) => { const b = e.currentTarget; api("POST", "/auth/verify-email/resend").then(() => { b.textContent = "Sent. Check your inbox."; }).catch((x) => { b.textContent = x.message; }); }}>Send the link again</button></Notice>;
}
