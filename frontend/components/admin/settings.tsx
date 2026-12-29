"use client";
import { ArrowDown, ArrowUp } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Load } from "@/components/account/load";
import { useLoad } from "@/components/account/use-load";
import { useAction, useShop } from "@/components/shop/provider";
import { Button } from "@/components/ui/button";
import { Check, Input, Select, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/format";
import { ImageField, Page, Panel } from "./ui";

type All = Record<string, Record<string, unknown>>;
type F = { k: string; n: string; h?: string; t?: "image" | "wide" | "area" | "color" | "state"; wide?: boolean };
/** The words here are for the shop owner. The keys match the API, which checks every value again. */
const GROUPS: { key: string; name: string; note?: string; fields: F[] }[] = [
  { key: "branding", name: "Brand", note: "The name, logo and colours used on every page, email and invoice.", fields: [{ k: "name", n: "Store name" }, { k: "tagline", n: "Tagline" }, { k: "logo_url", n: "Logo", t: "image", h: "PNG or WebP with a clear background, about 800 × 200." }, { k: "logo_dark_url", n: "Logo for dark backgrounds", t: "image" }, { k: "favicon_url", n: "Browser tab icon", t: "image", h: "Square, 512 × 512." }, { k: "color_primary", n: "Main colour", t: "color", h: "Buttons and highlights. Text on it is white, so choose a dark enough colour." }, { k: "color_ink", n: "Dark colour", t: "color", h: "Footer and dark panels." }, { k: "color_accent", n: "Accent colour", t: "color" }] },
  { key: "contact", name: "Contact", fields: [{ k: "email", n: "Email" }, { k: "phone", n: "Phone" }, { k: "phone_alt", n: "Second phone" }, { k: "whatsapp", n: "WhatsApp number", h: "With country code, such as 919500072201." }, { k: "hours", n: "Opening hours" }, { k: "address", n: "Address", t: "area", wide: true }] },
  { key: "social", name: "Social links", note: "Only the ones you fill in are shown.", fields: ["instagram", "youtube", "linkedin", "facebook", "x", "github"].map((k) => ({ k, n: k === "x" ? "X" : titleCase(k), h: undefined })) },
  { key: "seller", name: "Company and GST", note: "Printed on invoices. The state decides CGST with SGST, or IGST.", fields: [{ k: "legal_name", n: "Legal name" }, { k: "gstin", n: "GSTIN", h: "15 characters. The state is read from it." }, { k: "pan", n: "PAN" }, { k: "cin", n: "CIN" }, { k: "state_code", n: "State", t: "state" }, { k: "address", n: "Registered address", t: "area", wide: true }, { k: "invoice_prefix", n: "Invoice prefix" }, { k: "credit_prefix", n: "Credit note prefix" }, { k: "invoice_footer", n: "Line at the bottom of invoices", wide: true }, { k: "grievance_officer", n: "Grievance officer" }, { k: "grievance_contact", n: "How to reach the officer" }] },
  { key: "checkout", name: "Checkout", fields: [{ k: "guest_checkout", n: "Let people buy without an account" }, { k: "cod_enabled", n: "Offer cash on delivery" }, { k: "cod_max_order", n: "Largest cash on delivery order (₹)" }, { k: "cod_fee", n: "Cash on delivery fee (₹)" }, { k: "free_shipping_above", n: "Free delivery above (₹)", h: "0 turns it off." }, { k: "shipping_gst_rate", n: "GST on delivery (%)" }, { k: "reservation_minutes", n: "Minutes to hold stock while paying" }, { k: "cart_days", n: "Days to keep a cart" }, { k: "min_order", n: "Smallest order (₹)" }] },
  { key: "shipping", name: "Delivery", fields: [{ k: "provider", n: "Default way to ship" }, { k: "default_pickup_pincode", n: "Pickup PIN code" }, { k: "handling_days", n: "Days to pack an order" }, { k: "return_window_days", n: "Days to ask for a return" }, { k: "max_parcel_weight_g", n: "Heaviest parcel (g)" }] },
  { key: "loyalty", name: "Points", fields: [{ k: "enabled", n: "Give points on orders" }, { k: "earn_per_100", n: "Points for each ₹100" }, { k: "point_value", n: "Value of one point (₹)" }, { k: "max_redeem_pct", n: "Most of an order that points can pay (%)" }, { k: "min_redeem", n: "Fewest points to use" }, { k: "referral_points", n: "Points for inviting a friend" }] },
  { key: "home", name: "Home page", note: "Drag is not needed. Use the arrows to change the order, and untick a section to hide it.", fields: [{ k: "sections", n: "Sections" }, { k: "builder_image", n: "Project Builder picture", t: "image", h: "1600 × 1200" }, { k: "bulk_image", n: "Bulk orders picture", t: "image", h: "1600 × 1200" }, { k: "about_image", n: "About us picture", t: "image", h: "1600 × 1000" }] },
  { key: "ai", name: "Assistant", fields: [{ k: "assistant_enabled", n: "Show the assistant" }, { k: "daily_messages_guest", n: "Messages a day for visitors" }, { k: "daily_messages_user", n: "Messages a day for customers" }, { k: "greeting", n: "First message", t: "area", wide: true }, { k: "extra_guidance", n: "Extra guidance for the assistant", t: "area", wide: true, h: "Such as products to prefer. It can never change prices, stock or orders." }, { k: "helper_enabled", n: "Send the genie to offer help", h: "He comes once in each visit, and a click on him opens the assistant." }, { k: "helper_seconds", n: "Seconds in the store before the genie comes" }, { k: "helper_message", n: "What the genie says", wide: true }] },
  { key: "seo", name: "Search and analytics", fields: [{ k: "default_description", n: "Description of the store", t: "area", wide: true }, { k: "google_site_verification", n: "Google Search Console code" }, { k: "ga_measurement_id", n: "Google Analytics ID", h: "Looks like G-XXXXXXX. Loads only after a visitor agrees." }, { k: "merchant_feed_enabled", n: "Publish the Google Merchant feed" }] },
  { key: "notifications", name: "Alerts", fields: [{ k: "low_stock_email", n: "Email for low stock alerts" }, { k: "abandoned_cart_enabled", n: "Remind people about a cart they left" }, { k: "abandoned_cart_hours", n: "Hours before the reminder" }] },
  { key: "localisation", name: "Languages", note: "Tamil and Hindi cover the menus and buttons. Product text stays in the language you write it in.", fields: [{ k: "languages", n: "Languages" }] },
  { key: "demo", name: "Sample catalogue", fields: [{ k: "is_demo_catalogue", n: "Show the notice that products are samples", h: "Turn this off after you replace the sample products." }] },
];

export function Settings() {
  const q = useLoad<All>("/admin/settings");
  return <Page title="Settings" sub="Changes appear in the store within a minute. No code is needed."><Load q={q}>{(d) => <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[190px_1fr]"><nav aria-label="Settings" className="no-bar sticky top-16 z-20 -mx-4 flex gap-1 overflow-x-auto bg-surface px-4 py-2 lg:top-20 lg:mx-0 lg:block lg:px-0">{GROUPS.map((g) => <a key={g.key} href={`#${g.key}`} className="flex min-h-9 items-center whitespace-nowrap rounded-md px-3 text-[length:var(--body)] text-muted hover:bg-tile hover:text-ink">{g.name}</a>)}</nav><div className="min-w-0 space-y-4">{GROUPS.map((g) => <Group key={g.key} g={g} start={d[g.key]} />)}</div></div>}</Load></Page>;
}
function Group({ g, start }: { g: (typeof GROUPS)[number]; start: Record<string, unknown> }) {
  const [f, setF] = useState(start), [base, setBase] = useState(start), { busy, run, errorFor } = useAction(), { store } = useShop(), changed = g.fields.filter(({ k }) => JSON.stringify(f[k]) !== JSON.stringify(base[k])), set = (k: string, v: unknown) => setF((x) => ({ ...x, [k]: v }));
  const save = async (e: React.FormEvent) => { e.preventDefault(); const body = Object.fromEntries(changed.map(({ k }) => [k, typeof base[k] === "number" ? Number(f[k]) : f[k]])); const r = await run(() => api<Record<string, unknown>>("PUT", `/admin/settings/${g.key}`, { body })); if (r) { setF(r); setBase(r); toast.success(`${g.name} saved`); } };
  const one = ({ k, n, h, t }: F) => {
    const v = f[k], err = errorFor(k);
    if (k === "sections") return <Sections value={v as string[]} set={(x) => set(k, x)} />;
    if (k === "languages") return <fieldset>{[["en", "English"], ["ta", "Tamil"], ["hi", "Hindi"]].map(([c, name]) => <Check key={c} label={name} disabled={c === "en"} checked={(v as string[]).includes(c)} onChange={(e) => set(k, e.target.checked ? [...(v as string[]), c] : (v as string[]).filter((x) => x !== c))} />)}</fieldset>;
    if (k === "provider") return <Select label={n} required value={String(v)} onChange={(e) => set(k, e.target.value)}><option value="manual">Our own courier booking</option><option value="shiprocket">Shiprocket</option></Select>;
    if (typeof base[k] === "boolean") return <Check label={n} hint={h} checked={!!v} onChange={(e) => set(k, e.target.checked)} className="self-end pb-2" />;
    if (t === "image") return <ImageField label={n} hint={h} value={String(v ?? "")} onChange={(x) => set(k, x)} />;
    if (t === "area") return <Textarea label={n} hint={h} rows={3} value={String(v ?? "")} onChange={(e) => set(k, e.target.value)} />;
    if (t === "state") return <Select label={n} required value={String(v)} onChange={(e) => set(k, e.target.value)} error={err}>{store.states.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}</Select>;
    if (t === "color") return <div className="flex items-end gap-2"><Input wrap="flex-1" label={n} required hint={h} error={err} value={String(v)} onChange={(e) => set(k, e.target.value)} className="font-mono text-sm" pattern="#[0-9a-fA-F]{6}" /><input type="color" aria-label={`Pick the ${n.toLowerCase()}`} value={/^#[0-9a-f]{6}$/i.test(String(v)) ? String(v) : "#000000"} onChange={(e) => set(k, e.target.value)} className={`h-11 w-14 cursor-pointer rounded-md border bg-bg p-1 ${h ? "mb-[27px]" : ""}`} /></div>;
    const num = typeof base[k] === "number";
    return <Input label={n} hint={h} error={err} type={num ? "number" : "text"} step={num ? "any" : undefined} min={num ? 0 : undefined} value={String(v ?? "")} onChange={(e) => set(k, e.target.value)} />;
  };
  return <form onSubmit={save}><Panel id={g.key} title={g.name} action={<Button type="submit" size="sm" busy={busy} disabled={!changed.length} variant={changed.length ? "primary" : "outline"}>Save</Button>}>{g.note && <p className="-mt-2 mb-4 text-sm text-muted">{g.note}</p>}<div className="grid grid-cols-1 gap-5 sm:grid-cols-2">{g.fields.map((x) => <div key={x.k} className={x.wide || x.k === "sections" ? "sm:col-span-2" : ""}>{one(x)}</div>)}</div></Panel></form>;
}
const HOME: Record<string, string> = { hero: "Main banner", categories: "Categories", best_sellers: "Best sellers", projects: "Projects and the Project Builder", deals: "Offers", kits: "Kits", new_arrivals: "New arrivals", brands: "Brands", guides: "Guides" };
function Sections({ value, set }: { value: string[]; set: (v: string[]) => void }) {
  const rows = [...value, ...Object.keys(HOME).filter((k) => !value.includes(k))], move = (i: number, by: number) => { const x = [...value]; [x[i], x[i + by]] = [x[i + by], x[i]]; set(x); };
  return <ul className="divide-y rounded-md border">{rows.map((k) => { const i = value.indexOf(k); return <li key={k} className="flex items-center gap-2 px-3 py-1.5"><Check className="flex-1" label={HOME[k] ?? titleCase(k)} checked={i >= 0} onChange={(e) => set(e.target.checked ? [...value, k] : value.filter((x) => x !== k))} />{i >= 0 && <><Button size="icon-sm" variant="ghost" disabled={i === 0} aria-label={`Move ${HOME[k]} up`} onClick={() => move(i, -1)}><ArrowUp className="size-4" /></Button><Button size="icon-sm" variant="ghost" disabled={i === value.length - 1} aria-label={`Move ${HOME[k]} down`} onClick={() => move(i, 1)}><ArrowDown className="size-4" /></Button></>}</li>; })}</ul>;
}
