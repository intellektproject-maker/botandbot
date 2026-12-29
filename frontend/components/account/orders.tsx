"use client";
import { ChevronRight, FileDown } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { ProductArt } from "@/components/art";
import { orderTone } from "@/components/checkout/order-view";
import { Pager } from "@/components/shop/pager";
import { Badge, Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { download, message } from "@/lib/api";
import { day, inr, plural } from "@/lib/format";
import type { OrderSummary, Page } from "@/lib/types";
import { Load, Title } from "./load";
import { useLoad } from "./use-load";

const None = ({ title }: { title: string }) => <Empty title={title} art={<ProductArt name="kit-arduino" />} action={<Button asChild><Link href="/products">Browse parts</Link></Button>} />;

export function OrderRows({ items }: { items: OrderSummary[] }) {
  return <ul className="divide-y rounded-xl border">{items.map((o) => <li key={o.number}><Link href={`/account/orders/${o.number}`} className="group flex items-center gap-4 p-4 transition hover:bg-surface sm:p-5"><div className="min-w-0 flex-1"><p className="flex flex-wrap items-center gap-x-3 gap-y-1"><b className="font-mono">{o.number}</b><Badge tone={orderTone(o.status)}>{o.status_label}</Badge></p><p className="mt-1 truncate">{o.preview.map((p) => p.name).join(", ")}</p><p className="text-sm text-muted">{day(o.created_at)}, {plural(o.item_count, "item")}</p></div><b className="num">{inr(o.grand_total)}</b><ChevronRight className="size-5 text-muted transition group-hover:translate-x-1" aria-hidden /></Link></li>)}</ul>;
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
  return <><Title>Invoices</Title><Load q={q}>{(d) => d.length ? <ul className="divide-y rounded-xl border">{d.map((i) => <li key={i.number} className="flex flex-wrap items-center gap-4 p-4"><div className="min-w-0 flex-1"><b className="font-mono">{i.number}</b><p className="text-sm text-muted">{i.kind === "invoice" ? "Tax invoice" : "Credit note"}, {day(i.date)}, order <Link className="link" href={`/account/orders/${i.order}`}>{i.order}</Link></p></div><b className="num">{inr(i.total)}</b><Button size="sm" variant="outline" onClick={() => get(i)}><FileDown className="size-4" aria-hidden />PDF<span className="sr-only"> {i.number}</span></Button></li>)}</ul> : <None title="No invoices yet" />}</Load></>;
}
