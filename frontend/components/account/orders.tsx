"use client";
import { ChevronRight, FileDown } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { orderTone } from "@/components/checkout/order-view";
import { Picture } from "@/components/shop/bits";
import { Pager } from "@/components/shop/pager";
import { Badge, Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { download, message } from "@/lib/api";
import { cn, day, inr, plural } from "@/lib/format";
import type { OrderSummary, Page } from "@/lib/types";
import { Load, Title } from "./load";
import { useLoad } from "./use-load";
import { Robot } from "@/components/shop/robot";

const None = ({ title }: { title: string }) => <Empty title={title} art={<Robot pose="parcel" stand="kit-arduino" />} action={<Button asChild><Link href="/products">Browse parts</Link></Button>} />;

/** Up to three product pictures, laid over each other. */
export function Thumbs({ items }: { items: OrderSummary["preview"] }) {
  const seen = items.filter((p) => p.art);
  return seen.length ? <span aria-hidden className="flex shrink-0 -space-x-5 sm:w-28">{seen.slice(0, 3).map((p, i) => <Picture key={i} image={p.image} alt="" art={p.art} className={cn("size-15 border bg-bg", i > 0 && "max-sm:hidden")} sizes="60px" />)}</span> : null;
}
export function OrderRows({ items }: { items: OrderSummary[] }) {
  return <ul className="panel divide-y overflow-hidden">{items.map((o) => <li key={o.number}><Link href={`/account/orders/${o.number}`} className="group flex items-center gap-4 p-4 transition hover:bg-surface sm:gap-5 sm:p-5"><Thumbs items={o.preview} /><div className="min-w-0 flex-1"><p className="flex flex-wrap items-center gap-x-3 gap-y-1"><b className="font-mono">{o.number}</b><Badge tone={orderTone(o.status)}>{o.status_label}</Badge></p><p className="mt-1 truncate">{o.preview.map((p) => p.name).join(", ")}</p><p className="text-sm text-muted">{day(o.created_at)}, {plural(o.item_count, "item")}</p></div><b className="num">{inr(o.grand_total)}</b><ChevronRight className="hidden size-5 shrink-0 text-muted transition sm:block group-hover:translate-x-1" aria-hidden /></Link></li>)}</ul>;
}
export function Orders() {
  const page = Number(useSearchParams().get("page")) || 1, q = useLoad<Page<OrderSummary>>(`/orders?page=${page}`);
  return <><Title>Orders</Title><Load q={q}>{(d) => d.items.length ? <><OrderRows items={d.items} /><Pager page={d.page} pages={d.pages} path="/account/orders" /></> : <None title="No orders yet" />}</Load></>;
}
export function Returns() {
  const q = useLoad<Page<OrderSummary>>("/orders?returns=true");
  return <><Title>Returns and refunds</Title><p className="mb-5 text-muted">To return something, open the order and choose &ldquo;Return items&rdquo;. Orders with a return, cancellation or refund are listed here.</p><Load q={q}>{(d) => d.items.length ? <OrderRows items={d.items} /> : <None title="No returns" />}</Load></>;
}
type Doc = { kind: string; id: number; number: string; date: string; total: string; order: string };
export function Invoices() {
  const q = useLoad<Doc[]>("/invoices");
  const get = (d: Doc) => download(d.kind === "invoice" ? `/orders/${d.order}/invoice` : `/credit-notes/${d.id}`, `${d.number.replaceAll("/", "-")}.pdf`).catch((e) => toast.error(message(e)));
  return <><Title>Invoices</Title><Load q={q}>{(d) => d.length ? <ul className="panel divide-y">{d.map((i) => <li key={i.number} className="flex flex-wrap items-center gap-4 p-4"><div className="min-w-0 flex-1"><b className="font-mono">{i.number}</b><p className="text-sm text-muted">{i.kind === "invoice" ? "Tax invoice" : "Credit note"}, {day(i.date)}, order <Link className="link" href={`/account/orders/${i.order}`}>{i.order}</Link></p></div><b className="num">{inr(i.total)}</b><Button size="sm" variant="outline" onClick={() => get(i)}><FileDown className="size-4" aria-hidden />PDF<span className="sr-only"> {i.number}</span></Button></li>)}</ul> : <None title="No invoices yet" />}</Load></>;
}
