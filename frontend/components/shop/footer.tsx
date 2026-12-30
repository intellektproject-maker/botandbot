"use client";
import { ChevronDown, Mail, MapPin, Phone } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/format";
import { LanguagePicker, Logo } from "./header";
import { useAction, useShop } from "./provider";

const COLUMNS: [string, [string, string][]][] = [
  ["Shop", [["/products", "All products"], ["/kits", "Robot kits"], ["/projects", "Projects"], ["/new-arrivals", "New arrivals"], ["/best-sellers", "Best sellers"], ["/offers", "Offers"], ["/brands", "Brands"]]],
  ["Build", [["/project-builder", "Project Builder"], ["/assistant", "Shopping assistant"], ["/bom", "Upload a parts list"], ["/compare", "Compare products"], ["/guides", "Guides and tutorials"]]],
  ["Help", [["/track", "Track an order"], ["/support", "Get support"], ["/faq", "Common questions"], ["/shipping-policy", "Shipping"], ["/cancellation-refund-policy", "Returns and refunds"], ["/cancellation-policy", "Cancelling an order"], ["/warranty-policy", "Warranty"]]],
  ["Company", [["/about", "About us"], ["/contact", "Contact"], ["/bulk-orders", "Schools and businesses"], ["/privacy-policy", "Privacy"], ["/terms-and-conditions", "Terms"], ["/grievance-redressal", "Complaints"]]],
];

export function Footer() {
  const { store, lang } = useShop(), { contact, seller, social } = store, { busy, run, errorFor } = useAction(), [done, setDone] = useState("");
  const path = usePathname();
  if (path === "/checkout") return <footer className="no-print mt-10 border-t py-6 text-sm text-muted"><div className="wrap flex max-w-6xl flex-wrap gap-x-6 gap-y-2"><span className="mr-auto">© {new Date().getFullYear()} {seller.legal_name}</span>{[["/shipping-policy", "Shipping"], ["/cancellation-policy", "Cancelling"], ["/cancellation-refund-policy", "Refunds"], ["/privacy-policy", "Privacy"], ["/terms-and-conditions", "Terms"], ["/support", "Help"]].map(([h, n]) => <Link key={h} href={h} className="hover:text-ink hover:underline">{n}</Link>)}</div></footer>;
  const links = Object.entries(social).filter(([, v]) => /^https:\/\//.test(v));
  return (
    <footer className="no-print mt-14 bg-navy pb-24 text-white lg:pb-8 [--line:rgb(255_255_255/.14)] [--muted:#a9b4c8] [--ink:#ffffff] [--link:#a9c2ff]">
      <div className="wrap grid gap-10 py-14 lg:grid-cols-[1.25fr_2fr]">
        <div>
          <Logo store={store} light />
          <p className="mt-4 max-w-sm text-muted">{store.branding.tagline}</p>
          <form method="post" className="mt-6 max-w-sm" onSubmit={async (e) => { e.preventDefault(); const email = String(new FormData(e.currentTarget).get("email")); const r = await run(() => api<{ message: string }>("POST", "/newsletter", { body: { email } }), { quiet: true }); if (r) setDone(r.message); }}>
            {done ? <Notice tone="ok">{done}</Notice> : <div className="flex items-end gap-2"><Input label="New parts and project ideas by email" name="email" type="email" required autoComplete="email" placeholder="you@example.com" error={errorFor("email")} wrap="flex-1" /><Button type="submit" variant="primary" busy={busy}>Join</Button></div>}
            <p className="mt-2 text-sm text-muted">Unsubscribe with one tap, any time.</p>
          </form>
        </div>
        <div className="border-t sm:hidden">{COLUMNS.map(([name, items]) => <details key={name} className="group border-b"><summary className="flex min-h-13 cursor-pointer list-none items-center justify-between font-semibold [&::-webkit-details-marker]:hidden">{name}<ChevronDown className="size-5 text-muted transition-transform group-open:rotate-180" aria-hidden /></summary><ul className="pb-3">{items.map(([href, label]) => <li key={href}><Link href={href} className="flex min-h-11 items-center text-muted hover:text-link">{label}</Link></li>)}</ul></details>)}</div>
        <div className="hidden grid-cols-4 gap-8 sm:grid">{COLUMNS.map(([name, items]) => <nav key={name} aria-label={name}><h2 className="mb-2 text-base">{name}</h2><ul>{items.map(([href, label]) => <li key={href}><Link href={href} className="inline-flex min-h-9 items-center text-muted hover:text-link hover:underline">{label}</Link></li>)}</ul></nav>)}</div>
      </div>
      <div className="wrap grid gap-6 border-t pt-8 text-sm text-muted md:grid-cols-2">
        <address className="space-y-1.5 not-italic">
          <p className="font-semibold text-ink">{seller.legal_name}</p>
          <p className="flex gap-2"><MapPin className="mt-0.5 size-4 shrink-0" aria-hidden />{seller.address}</p>
          <p className="flex flex-wrap gap-x-5 gap-y-1"><a href={`tel:${contact.phone.replace(/\s/g, "")}`} className="inline-flex min-h-[24px] items-center gap-2 hover:text-link"><Phone className="size-4" aria-hidden />{contact.phone}</a><a href={`mailto:${contact.email}`} className="inline-flex min-h-[24px] items-center gap-2 hover:text-link"><Mail className="size-4" aria-hidden />{contact.email}</a></p>
          {(seller.gstin || seller.cin) && <p>{seller.gstin && `GSTIN ${seller.gstin}`}{seller.gstin && seller.cin && ", "}{seller.cin && `CIN ${seller.cin}`}</p>}
          {seller.grievance_officer && <p>{seller.grievance_title}: {seller.grievance_officer}{seller.grievance_contact && `, ${seller.grievance_contact}`}. <Link href="/grievance-redressal" className="hover:text-link hover:underline">How to complain</Link></p>}
        </address>
        <div className="space-y-2 md:text-right">
          {links.length > 0 && <ul className="flex flex-wrap gap-4 md:justify-end">{links.map(([k, v]) => <li key={k}><a href={v} rel="noopener noreferrer" target="_blank" className="hover:text-link hover:underline">{k === "x" ? "X" : k === "linkedin" ? "LinkedIn" : k === "youtube" ? "YouTube" : k === "github" ? "GitHub" : titleCase(k)}</a></li>)}</ul>}
          <p>Prices are in rupees and include GST.</p>
          {/^G-[A-Z0-9]+$/.test(store.seo.ga_measurement_id) && <p><button type="button" className="min-h-[24px] hover:text-link hover:underline" onClick={() => window.dispatchEvent(new Event("cookie-settings"))}>Cookie settings</button></p>}
          <p>© {new Date().getFullYear()} {seller.legal_name}. Product names belong to their owners.</p>
          <div className="md:flex md:justify-end"><LanguagePicker langs={store.localisation.languages} lang={lang} /></div>
        </div>
      </div>
    </footer>
  );
}
