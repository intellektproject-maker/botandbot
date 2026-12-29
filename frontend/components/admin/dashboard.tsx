"use client";
import { ArrowRight, Download, TriangleAlert } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { useLoad } from "@/components/account/use-load";
import { useShop } from "@/components/shop/provider";
import { Notice, Skeleton } from "@/components/ui/bits";
import { Button, buttonStyles } from "@/components/ui/button";
import { download, message } from "@/lib/api";
import { cn, inr, titleCase } from "@/lib/format";
import type { Money } from "@/lib/types";
import { useCan } from "./shell";
import { Page, Panel, Status, Table } from "./ui";

const DailyChart = dynamic(() => import("./daily-chart").then((m) => m.DailyChart), { ssr: false, loading: () => <Skeleton className="h-72" /> });

type Dash = {
  sales: Money; orders: number; average_order: Money; revenue: Money; received: Money; refunds: Money; today_sales: Money; pending: number; to_pack: number; shipped: number; delivered: number; new_customers: number; low_stock_count: number; out_of_stock_count: number;
  low_stock: { id: number; sku: string; name: string; low: number; free: number }[]; daily: { date: string; sales: Money; orders: number }[]; by_state: { state: string; sales: Money; orders: number }[]; best_sellers: { name: string; qty: number; sales: Money }[];
  by_category: { category: string; sales: Money }[]; payments: { method: string; orders: number; sales: Money }[]; attention: { number: string; message: string }[]; todo: Record<"tickets" | "reviews" | "questions" | "returns" | "quotes", number>; start: string; end: string;
};

/** Dates are India dates, the same ones the reports and GST invoices use. */
const iso = (d: Date) => new Date(d.getTime() + 330 * 60000).toISOString().slice(0, 10);
const back = (n: number) => iso(new Date(Date.now() - n * 864e5));
export function ranges(): [string, string, string][] {
  const t = iso(new Date()), y = Number(t.slice(0, 4)), fy = Number(t.slice(5, 7)) >= 4 ? y : y - 1;
  return [["Today", t, t], ["7 days", back(6), t], ["30 days", back(29), t], ["This month", `${t.slice(0, 7)}-01`, t], ["Financial year", `${fy}-04-01`, t]];
}
export function RangePicker({ start, end, set }: { start: string; end: string; set: (a: string, b: string) => void }) {
  return (
    <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
      <div className="no-bar flex max-w-full overflow-x-auto rounded-md border bg-bg p-0.5" role="group" aria-label="Period">{ranges().map(([n, a, b]) => <button key={n} type="button" aria-pressed={start === a && end === b} onClick={() => set(a, b)} className="h-9 whitespace-nowrap rounded-sm px-3 text-sm font-medium text-muted hover:text-ink aria-pressed:bg-tile aria-pressed:text-ink">{n}</button>)}</div>
      <div className="flex items-center gap-1.5 text-sm"><input type="date" aria-label="From" value={start} max={end} onChange={(e) => e.target.value && set(e.target.value, end)} className="h-10 rounded-md border bg-bg px-2" /><span className="text-muted">to</span><input type="date" aria-label="To" value={end} min={start} onChange={(e) => e.target.value && set(start, e.target.value)} className="h-10 rounded-md border bg-bg px-2" /></div>
    </div>
  );
}

function Tile({ name, value, note, lead }: { name: string; value: string; note?: string; lead?: boolean }) {
  return <div className="panel p-4"><p className="text-sm text-muted">{name}</p><p className={cn("num mt-1 font-semibold tracking-tight", lead ? "text-[1.875rem] leading-9" : "text-[1.4375rem] leading-9")}>{value}</p>{note && <p className="text-sm text-muted">{note}</p>}</div>;
}
/** Ranked amounts: one hue, value at the end, the name in text ink. */
function Bars({ rows, empty }: { rows: { name: string; value: number; note?: string }[]; empty: string }) {
  if (!rows.length) return <p className="py-8 text-center text-muted">{empty}</p>;
  const top = Math.max(...rows.map((r) => r.value), 1);
  return <ul className="space-y-3">{rows.map((r) => <li key={r.name} title={r.note}><div className="flex items-baseline justify-between gap-3 text-[length:var(--body)]"><span className="truncate">{r.name}</span><span className="num font-medium">{inr(r.value)}</span></div><div className="mt-1 h-2"><div className="h-full rounded-r-sm bg-[var(--chart)]" style={{ width: `${Math.max(0.5, (r.value / top) * 100)}%` }} /></div></li>)}</ul>;
}

export function Dashboard() {
  const params = useSearchParams(), router = useRouter(), here = usePathname(), can = useCan(), { store } = useShop(), [t] = useState(ranges);
  const start = params.get("start") ?? t[2][1], end = params.get("end") ?? t[2][2], q = useLoad<Dash>(can("reports.view") ? `/admin/dashboard?start=${start}&end=${end}` : null), d = q.data;
  const [measure, setMeasure] = useState<"sales" | "orders">("sales"), [table, setTable] = useState(false);
  if (!can("reports.view")) return <Page title={`Welcome to ${store.branding.name}`} sub="Choose a section from the menu. Your role decides what you can open."><span /></Page>;
  const set = (a: string, b: string) => router.replace(`${here}?start=${a}&end=${b}`, { scroll: false });
  const jobs = d ? ([["Orders to pack", d.to_pack, "/admin/orders?status=payment_confirmed,confirmed,processing", "orders.view"], ["Orders that need a decision", d.attention.length, "/admin/orders?attention=true", "orders.view"], ["Returns to review", d.todo.returns, "/admin/returns?status=requested", "orders.manage"], ["Quotes to price", d.todo.quotes, "/admin/quotations?status=requested", "quotes.manage"],
    ["Open support tickets", d.todo.tickets, "/admin/tickets?status=open", "support.manage"], ["Reviews to check", d.todo.reviews, "/admin/reviews", "reviews.moderate"], ["Questions to answer", d.todo.questions, "/admin/reviews/questions", "reviews.moderate"], ["Products low on stock", d.low_stock_count, "/admin/inventory?state=low", "inventory.manage"], ["Products out of stock", d.out_of_stock_count, "/admin/inventory?state=out", "inventory.manage"]] as const).filter(([, n, , p]) => n > 0 && can(p)) : [];
  return (
    <Page title="Dashboard" sub="Sales count paid orders and cash on delivery orders. All amounts include GST." actions={<Button variant="outline" onClick={() => download(`/admin/reports/orders?start=${start}&end=${end}&format=xlsx`, "orders.xlsx").catch((e) => toast.error(message(e)))}><Download className="size-4" aria-hidden />Download for Excel</Button>}>
      <div className="mb-5"><RangePicker start={start} end={end} set={set} /></div>
      {q.error && <Notice tone="bad">{q.error}</Notice>}
      {!d ? !q.error && <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">{[1, 2, 3, 4].map((x) => <Skeleton key={x} className="h-28" />)}<Skeleton className="h-80 sm:col-span-2 lg:col-span-4" /></div> : (
        <div className={cn("space-y-4 transition-opacity", q.loading && "opacity-60")} aria-busy={q.loading}>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
            <Tile lead name="Sales" value={inr(d.sales)} note={`${inr(d.today_sales)} today`} /><Tile lead name="Orders" value={d.orders.toLocaleString("en-IN")} note={`${inr(d.average_order)} on average`} />
            <Tile lead name="Money received" value={inr(d.received)} note={`${inr(d.refunds)} refunded`} /><Tile lead name="New customers" value={d.new_customers.toLocaleString("en-IN")} note={`${d.delivered} delivered, ${d.shipped} on the way`} />
          </div>
          <Panel title="Waiting for you">{jobs.length ? <ul className="grid grid-cols-1 gap-x-8 sm:grid-cols-2 xl:grid-cols-3">{jobs.map(([n, c, href]) => <li key={n} className="border-b last:border-0"><Link href={href} className="group flex min-h-12 items-center gap-3 hover:text-link"><span className="num min-w-9 text-lg font-semibold">{c}</span><span className="flex-1">{n}</span><ArrowRight className="size-4 text-muted transition-transform group-hover:translate-x-1" aria-hidden /></Link></li>)}</ul> : <p className="text-muted">Nothing is waiting. New orders and questions appear here.</p>}</Panel>
          <Panel title={measure === "sales" ? "Sales each day" : "Orders each day"} action={<div className="flex gap-1.5"><div className="flex rounded-md border p-0.5" role="group" aria-label="Show">{(["sales", "orders"] as const).map((m) => <button key={m} type="button" aria-pressed={measure === m} onClick={() => setMeasure(m)} className="h-8 rounded-sm px-3 text-sm font-medium text-muted aria-pressed:bg-tile aria-pressed:text-ink">{titleCase(m)}</button>)}</div><Button size="sm" variant="ghost" aria-pressed={table} onClick={() => setTable((x) => !x)}>{table ? "Chart" : "Table"}</Button></div>}>
            {table ? <div className="max-h-80 overflow-y-auto"><Table caption="Sales and orders each day" rows={[...d.daily].reverse()} cols={[{ head: "Day", cell: (r) => new Date(r.date).toLocaleDateString("en-IN", { day: "numeric", month: "short", weekday: "short", timeZone: "UTC" }) }, { head: "Orders", num: true, cell: (r) => r.orders }, { head: "Sales", num: true, cell: (r) => inr(r.sales) }]} /></div> : <DailyChart rows={d.daily} measure={measure} />}
          </Panel>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Panel title="Sales by category"><Bars rows={d.by_category.slice(0, 8).map((x) => ({ name: x.category, value: Number(x.sales) }))} empty="No sales in this period." /></Panel>
            <Panel title="Sales by state"><Bars rows={d.by_state.slice(0, 8).map((x) => ({ name: x.state, value: Number(x.sales), note: `${x.orders} orders` }))} empty="No sales in this period." /></Panel>
          </div>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Panel title="Best sellers" className="p-0 sm:p-0 [&>div:first-child]:mb-1 [&>div:first-child]:px-4 [&>div:first-child]:pt-4">{d.best_sellers.length ? <Table rows={d.best_sellers} cols={[{ head: "Product", wide: true, cell: (r) => <span className="line-clamp-1">{r.name}</span> }, { head: "Sold", num: true, cell: (r) => r.qty }, { head: "Sales", num: true, cell: (r) => inr(r.sales) }]} /> : <p className="py-8 text-center text-muted">No sales in this period.</p>}</Panel>
            <Panel title="Stock to reorder" className="p-0 sm:p-0 [&>div:first-child]:mb-1 [&>div:first-child]:px-4 [&>div:first-child]:pt-4" action={can("inventory.manage") && <Link href="/admin/purchase-orders" className="link text-sm">Purchase orders</Link>}>{d.low_stock.length ? <Table rows={d.low_stock} cols={[{ head: "Product", wide: true, cell: (r) => <><span className="line-clamp-1">{r.name}</span><span className="font-mono text-xs text-muted">{r.sku}</span></> }, { head: "Free", num: true, cell: (r) => <Status v={r.free <= 0 ? "out" : "low"} label={r.free <= 0 ? "Out of stock" : `${r.free} left`} /> }]} /> : <p className="py-8 text-center text-muted">Everything is above its reorder level.</p>}</Panel>
          </div>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Panel title="How customers paid"><Bars rows={d.payments.map((x) => ({ name: `${x.method === "cod" ? "Cash on delivery" : titleCase(x.method)} (${x.orders})`, value: Number(x.sales) }))} empty="No payments in this period." /></Panel>
            <Panel title="Orders that need a decision">{d.attention.length ? <ul className="divide-y">{d.attention.slice(0, 6).map((a) => <li key={a.number}><Link href={`/admin/orders/${a.number}`} className="flex gap-3 py-2.5 hover:text-link"><TriangleAlert className="mt-0.5 size-4.5 shrink-0 text-warn" aria-hidden /><span><span className="num font-medium">{a.number}</span><span className="block text-sm text-muted">{a.message}</span></span></Link></li>)}</ul> : <p className="py-8 text-center text-muted">No problems with any order.</p>}</Panel>
          </div>
          <p className="text-sm text-muted">Need GST, stock or payment files? <Link href="/admin/reports" className={cn(buttonStyles({ variant: "ghost", size: "sm" }), "link px-1")}>Open reports</Link></p>
        </div>
      )}
    </Page>
  );
}
