"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { useAction, useShop } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/field";
import { useHuman } from "@/components/ui/human";
import { api } from "@/lib/api";
import { inr } from "@/lib/format";
import type { Card } from "@/lib/types";

export const TOPICS = [["order", "An order or delivery"], ["payment", "A payment or refund"], ["return", "A return or warranty"], ["product", "A product or how to use it"], ["bulk", "A bulk or school order"], ["general", "Something else"], ["grievance", "A complaint for the grievance officer"], ["privacy", "My personal data"]] as const;

export function TicketForm() {
  const { me } = useShop(), q = useSearchParams(), { busy, run, error, errorFor } = useAction(), [done, setDone] = useState(""), human = useHuman(), topic = TOPICS.find(([k]) => k === q.get("topic"))?.[0], [about, setAbout] = useState<string>(topic ?? (q.get("order") ? "order" : "product"));
  if (done) return <Notice tone="ok"><b>We have your message.</b> Your ticket number is <span className="font-mono">{done}</span>. We reply by email.{me && <> You can also follow it in <Link href="/account/support" className="link">your account</Link>.</>}</Notice>;
  return (
    <form method="post" key={me?.id ?? 0} className="grid gap-4 sm:grid-cols-2" onSubmit={async (e) => { e.preventDefault(); const r = await run(() => api<{ number: string }>("POST", "/support/tickets", { headers: human.headers(), body: Object.fromEntries(new FormData(e.target as HTMLFormElement)) }), { quiet: true }); if (r) setDone(r.number); }}>
      <Input label="Your name" name="name" required minLength={2} defaultValue={me?.name} autoComplete="name" error={errorFor("name")} /><Input label="Email" name="email" type="email" required defaultValue={me?.email} readOnly={!!me} autoComplete="email" error={errorFor("email")} />
      <Select label="What is it about?" name="category" required value={about} onChange={(e) => setAbout(e.target.value)} hint={about === "grievance" ? "You get a complaint number. We reply in 48 hours and solve it within one month." : about === "privacy" ? "To see, correct or delete your data. We finish within 30 days." : undefined}>{TOPICS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</Select><Input label="Order number" name="order_number" defaultValue={(q.get("order") ?? "").slice(0, 30)} className="font-mono" maxLength={30} />
      <Input wrap="sm:col-span-2" label="Subject" name="subject" required minLength={4} maxLength={160} error={errorFor("subject")} /><Textarea wrap="sm:col-span-2" label="Your message" name="message" required minLength={10} maxLength={5000} rows={6} error={errorFor("message")} />
      {error && !error.field && <Notice tone="bad" className="sm:col-span-2">{error.message}</Notice>}<div className="space-y-4 sm:col-span-2">{human.widget}<Button type="submit" size="lg" busy={busy}>Send message</Button></div>
    </form>
  );
}

const ORG = ["School", "College or university", "Research lab", "Startup or company", "Reseller", "Government", "Individual"];

export function QuoteForm({ bulk }: { bulk?: boolean }) {
  const { me, cart } = useShop(), q = useSearchParams(), { busy, run, error, errorFor } = useAction(), [done, setDone] = useState<{ number: string; token: string } | null>(null), [lines, setLines] = useState<{ card: Card; qty: number }[]>([]), [find, setFind] = useState(""), [found, setFound] = useState<Card[]>([]), human = useHuman();
  const product = q.get("product"), kit = q.get("kind") === "custom_kit";
  useEffect(() => { if (product && /^\d+$/.test(product)) api<Card[]>("GET", `/products/by-ids?ids=${product}`).then((c) => setLines(c.slice(0, 1).map((card) => ({ card, qty: Number(q.get("qty")) || 10 })))).catch(() => {}); }, [product]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (find.trim().length < 2) return; const c = new AbortController(), id = setTimeout(() => api<{ items: Card[] }>("GET", `/search?per_page=6&q=${encodeURIComponent(find)}`, { signal: c.signal }).then((r) => setFound(r.items)).catch(() => {}), 250); return () => { clearTimeout(id); c.abort(); }; }, [find]);
  const add = (card: Card, qty = 10) => { if (!lines.some((l) => l.card.variant_id === card.variant_id)) setLines((x) => [...x, { card, qty }]); setFind(""); setFound([]); };
  const fromCart = async () => { const ids = [...new Set(cart!.items.map((i) => i.product_id))], cards = await api<Card[]>("GET", `/products/by-ids?ids=${ids.join(",")}`); setLines(cart!.items.flatMap((i) => { const card = cards.find((c) => c.id === i.product_id); return card ? [{ card: { ...card, variant_id: i.variant_id, name: i.name, price: i.unit_price }, qty: i.qty }] : []; })); };
  if (done) return <div className="space-y-4"><Notice tone="ok"><b>Request {done.number} is with our team.</b> We send a quotation with prices and how long it is valid.</Notice><Button asChild><Link href={`/quotations/${done.number}?token=${done.token}`}>See your request</Link></Button><p className="text-sm text-muted">We also emailed you this link. Keep it private, because anyone who has it can open the request.</p></div>;
  return (
    <form method="post" key={me?.id ?? 0} className="space-y-6" onSubmit={async (e) => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.target as HTMLFormElement)); const r = await run(() => api<{ number: string; token: string }>("POST", "/quotations", { headers: human.headers(), body: { ...f, gstin: String(f.gstin ?? "").toUpperCase(), kind: kit ? "custom_kit" : bulk ? "bulk" : "quote", items: lines.filter((l) => l.qty > 0).map((l) => ({ variant_id: l.card.variant_id, qty: l.qty })) } }), { quiet: true }); if (r) { setDone(r); window.scrollTo({ top: 0 }); } }}>
      <fieldset><legend className="mb-3 text-lg font-bold">{kit ? "Parts you have in mind" : "Products"}</legend>
        <div className="relative"><Input label="Add a product" hideLabel placeholder="Search by name or SKU" value={find} onChange={(e) => setFind(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); if (found[0]) add(found[0]); } }} />{find.trim().length > 1 && found.length > 0 && <ul className="absolute inset-x-0 top-12 z-10 overflow-hidden rounded-lg border bg-bg shadow-lift">{found.map((c) => <li key={c.id}><button type="button" onClick={() => add(c)} className="flex min-h-11 w-full items-center justify-between gap-3 px-4 py-2 text-left hover:bg-tile"><span className="font-semibold">{c.name}</span><span className="num text-sm text-muted">{inr(c.price)}</span></button></li>)}</ul>}</div>
        {!!cart?.items.length && !lines.length && <button type="button" onClick={() => void run(fromCart)} className="link mt-2 min-h-9">Use the {cart.items.length} products in my cart</button>}
        <ul className="mt-2 divide-y">{lines.map((l, i) => <li key={l.card.variant_id} className="flex items-center gap-3 py-2.5"><span className="min-w-0 flex-1"><b>{l.card.name}</b><span className="num block text-sm text-muted">{inr(l.card.price)} each today</span></span><input type="number" min={1} max={100000} aria-label={`Quantity of ${l.card.name}`} value={l.qty} onChange={(e) => setLines(lines.map((x, j) => (j === i ? { ...x, qty: Number(e.target.value) } : x)))} className="num h-11 w-24 rounded-md border bg-bg px-3" /><button type="button" aria-label={`Remove ${l.card.name}`} onClick={() => setLines(lines.filter((_, j) => j !== i))} className="grid size-10 place-items-center rounded-full text-muted hover:bg-bad-bg hover:text-bad"><X className="size-5" /></button></li>)}</ul>
      </fieldset>
      <Textarea label={kit ? "Describe the kit" : "Anything else we should know"} name="requirement" required={!lines.length} minLength={lines.length ? undefined : 10} maxLength={5000} rows={5} defaultValue={(q.get("note") ?? "").slice(0, 1000)} placeholder={kit ? "What it should do, how many kits, age group, and your budget per kit" : "Delivery date, place, brand preference, or parts we do not list"} error={errorFor("requirement")} />
      <fieldset className="grid gap-4 sm:grid-cols-2"><legend className="mb-3 text-lg font-bold">Your details</legend>
        <Input label="Name" name="name" required minLength={2} defaultValue={me?.name} autoComplete="name" error={errorFor("name")} /><Input label="Email" name="email" type="email" required defaultValue={me?.email} autoComplete="email" error={errorFor("email")} /><Input label="Mobile" name="phone" type="tel" required defaultValue={me?.phone ?? ""} autoComplete="tel" error={errorFor("phone")} /><Input label="Organisation" name="organisation" required={bulk} defaultValue={me?.company_name} maxLength={160} autoComplete="organization" /><Select label="Type" name="organisation_type"><option value="">Choose</option>{ORG.map((o) => <option key={o}>{o}</option>)}</Select><Input label="GSTIN" name="gstin" defaultValue={me?.gstin} maxLength={15} className="font-mono uppercase" error={errorFor("gstin")} />
      </fieldset>
      {error && !error.field && <Notice tone="bad">{error.message}</Notice>}{human.widget}<Button type="submit" size="lg" busy={busy}>Ask for a quotation</Button>
    </form>
  );
}
