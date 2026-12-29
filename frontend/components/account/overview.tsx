"use client";
import { Copy, FileText, Gift, MapPin, Package } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { toast } from "sonner";
import { ProductArt } from "@/components/art";
import { PartList } from "@/components/projects/parts";
import { useAction, useShop } from "@/components/shop/provider";
import { Badge, Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cn, day, dayTime, inr, plural, titleCase } from "@/lib/format";
import type { Bom, OrderSummary, Page, Quotation } from "@/lib/types";
import { Load, Title } from "./load";
import { OrderRows } from "./orders";
import { useLoad } from "./use-load";

export function Overview() {
  const { me, store } = useShop(), q = useLoad<Page<OrderSummary>>("/orders?page=1");
  if (!me) return null;
  const tiles = [["/account/orders", "Orders", "Track, cancel or return", Package], ["/account/invoices", "Invoices", "Download GST invoices", FileText], ["/account/addresses", "Addresses", "Check out faster", MapPin], ...(store.loyalty.enabled ? [["/account/rewards", "Rewards", "Points and referrals", Gift] as const] : [])] as const;
  return <><Title action={me.is_staff ? <Button asChild variant="dark"><Link href="/admin">Open store admin</Link></Button> : undefined}>Hello, {me.name.split(" ")[0]}</Title><ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{tiles.map(([h, n, s, Icon]) => <li key={h}><Link href={h} className="lift block rounded-xl bg-surface p-5"><Icon className="mb-3 size-6 text-link" aria-hidden /><b className="block">{n}</b><span className="text-sm text-muted">{s}</span></Link></li>)}</ul><h2 className="mb-4 mt-10 text-xl">Recent orders</h2><Load q={q}>{(d) => d.items.length ? <OrderRows items={d.items.slice(0, 4)} /> : <Empty title="No orders yet" art={<ProductArt name="kit-arduino" />} action={<Button asChild><Link href="/projects">Find a project to build</Link></Button>} />}</Load></>;
}

type Loyalty = { balance: number; referral_code: string; settings: Record<string, number | boolean>; history: { points: number; reason: string; at: string }[] };
export function Rewards() {
  const q = useLoad<Loyalty>("/loyalty"), { store } = useShop();
  return <><Title>Reward points</Title><Load q={q}>{(d) => { const link = typeof window === "undefined" ? "" : `${window.location.origin}/register?ref=${d.referral_code}`; return <><div className="grid gap-4 sm:grid-cols-2"><div className="rounded-xl bg-navy p-6 text-white"><p className="text-white/80">Your balance</p><p className="num text-5xl font-bold">{d.balance}</p><p className="mt-1 text-white/80">Worth {inr(d.balance * store.loyalty.point_value)} at checkout</p></div><div className="rounded-xl bg-surface p-6"><h2 className="text-lg">Invite a friend</h2><p className="mt-1 text-muted">You both get points after their first order is delivered.</p><Button variant="outline" size="sm" className="mt-4" onClick={() => navigator.clipboard.writeText(link).then(() => toast.success("Link copied"), () => toast.error(link))}><Copy className="size-4" aria-hidden />Copy my link</Button><p className="mt-2 font-mono text-sm">{d.referral_code}</p></div></div><p className="mt-5 text-muted">You earn {store.loyalty.earn_per_100} {store.loyalty.earn_per_100 === 1 ? "point" : "points"} for every {inr(100)} you spend, added after delivery.</p>{d.history.length > 0 && <ul className="mt-5 divide-y rounded-xl border">{d.history.map((h, i) => <li key={i} className="flex justify-between gap-4 p-4"><div><b>{titleCase(h.reason)}</b><p className="text-sm text-muted">{day(h.at)}</p></div><b className={cn("num", h.points > 0 && "text-ok")}>{h.points > 0 ? "+" : ""}{h.points}</b></li>)}</ul>}</>; }}</Load></>;
}

type Saved = Bom & { id: number; name: string; created_at: string; missing: number };
export function SavedProjects() {
  const q = useLoad<Saved[]>("/ai/saved-projects"), { addMany } = useShop(), { run, busy } = useAction();
  return <><Title action={<Button asChild><Link href="/project-builder">New project</Link></Button>}>Saved projects</Title><Load q={q}>{(d) => d.length ? <div className="space-y-4">{d.map((p) => <details key={p.id} className="rounded-xl border"><summary className="flex cursor-pointer flex-wrap items-center gap-3 p-5"><b className="flex-1">{p.name}</b><span className="text-sm text-muted">{plural(p.items.length, "part")}</span><b className="num">{inr(p.total)}</b></summary><div className="border-t p-5">{p.missing > 0 && <p className="mb-3 text-warn">{plural(p.missing, "part")} from this list {p.missing === 1 ? "is" : "are"} no longer sold.</p>}<PartList items={p.items} /><div className="mt-4 flex flex-wrap gap-3"><Button size="sm" busy={busy} onClick={() => run(() => addMany(p.items.filter((i) => i.in_stock).map((i) => ({ variant_id: i.variant_id, qty: i.qty }))))}>Add available parts to cart</Button><Button size="sm" variant="outline" onClick={async () => { await run(() => api("DELETE", `/ai/saved-projects/${p.id}`)); q.reload(); }}>Delete</Button></div></div></details>)}</div> : <Empty title="No saved projects" art={<ProductArt name="robot" />} action={<Button asChild><Link href="/project-builder">Plan a project</Link></Button>}>Save a parts list from the project builder to come back to it.</Empty>}</Load></>;
}

export function Quotations() {
  const q = useLoad<Quotation[]>("/quotations");
  return <><Title action={<Button asChild><Link href="/request-quote">Request a quote</Link></Button>}>Quotations</Title><Load q={q}>{(d) => d.length ? <ul className="divide-y rounded-xl border">{d.map((x) => <li key={x.id}><Link href={`/quotations/${x.number}`} className="flex items-center gap-4 p-5 hover:bg-surface"><div className="flex-1"><b className="font-mono">{x.number}</b> <Badge tone={x.status === "sent" ? "warn" : x.status === "accepted" || x.status === "converted" ? "ok" : "neutral"}>{titleCase(x.status)}</Badge><p className="text-sm text-muted">{day(x.created_at)}, {plural(x.items.length, "product")}</p></div>{x.total && <b className="num">{inr(x.total)}</b>}</Link></li>)}</ul> : <Empty title="No quotations">Ask for prices on larger quantities or custom kits.</Empty>}</Load></>;
}

type Notes = { unread: number; items: { id: number; title: string; body: string; link: string; read: boolean; at: string }[] };
export function Notifications() {
  const q = useLoad<Notes>("/notifications");
  useEffect(() => { if (q.data?.unread) api("POST", "/notifications/read").catch(() => {}); }, [q.data]);
  const inner = (l: string) => { try { const u = new URL(l, window.location.origin); return u.pathname + u.search; } catch { return ""; } };
  return <><Title>Notifications</Title><Load q={q}>{(d) => d.items.length ? <ul className="divide-y rounded-xl border">{d.items.map((n) => <li key={n.id} className="flex gap-3 p-5"><span aria-hidden className={cn("mt-2 size-2.5 shrink-0 rounded-full", n.read ? "bg-line" : "bg-brand")} /><div><b>{n.title}</b>{!n.read && <span className="sr-only"> (new)</span>}<p className="whitespace-pre-line text-muted">{n.body}</p><p className="mt-1 text-sm text-muted">{dayTime(n.at)} {n.link && <Link href={inner(n.link)} className="link ml-2">Open</Link>}</p></div></li>)}</ul> : <Empty title="Nothing new">Order updates and stock alerts appear here.</Empty>}</Load></>;
}
