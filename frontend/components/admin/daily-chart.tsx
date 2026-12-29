"use client";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { inr } from "@/lib/format";

const short = (v: string) => new Date(v).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });
/** One style on the whole axis, chosen by its largest value. */
const compact = (n: number, top: number) => (n === 0 || top < 1e4 ? inr(n) : top >= 1e7 ? `₹${+(n / 1e7).toFixed(1)}Cr` : top >= 1e5 ? `₹${+(n / 1e5).toFixed(1)}L` : `₹${+(n / 1e3).toFixed(1)}K`);
/** Round steps such as 10, 20, 25 or 50, so the axis reads easily. */
function scale(max: number) {
  const raw = Math.max(max, 1) / 4, pow = 10 ** Math.floor(Math.log10(raw)), step = Math.max(1, [1, 2, 2.5, 5, 10].find((x) => x * pow >= raw)! * pow), ticks = [0];
  while (ticks[ticks.length - 1] < max) ticks.push(ticks[ticks.length - 1] + step);
  return ticks.length > 1 ? ticks : [0, step];
}

/** One measure at a time on one axis, in one colour. The table view beside it holds every figure. */
export function DailyChart({ rows, measure }: { rows: { date: string; sales: string; orders: number }[]; measure: "sales" | "orders" }) {
  const data = rows.map((r) => ({ date: r.date, sales: Number(r.sales), orders: r.orders })), few = data.length <= 14, money = measure === "sales", ticks = scale(Math.max(...data.map((d) => d[measure]), 0)), top = ticks[ticks.length - 1];
  const frame = <><CartesianGrid vertical={false} stroke="var(--line)" /><XAxis dataKey="date" tickFormatter={short} tickLine={false} axisLine={{ stroke: "var(--line)" }} tick={{ fill: "var(--muted)", fontSize: 13 }} minTickGap={28} dy={6} height={34} />
    <YAxis ticks={ticks} domain={[0, top]} tickFormatter={(v: number) => (money ? compact(v, top) : String(v))} tickLine={false} axisLine={false} width={62} tick={{ fill: "var(--muted)", fontSize: 13 }} />
    <Tooltip cursor={few ? { fill: "var(--tile)" } : { stroke: "var(--muted)", strokeWidth: 1 }} content={({ active, payload }) => { const p = payload?.[0]?.payload as (typeof data)[number] | undefined; return active && p ? <div className="rounded-md border bg-bg px-3.5 py-2.5 text-sm shadow-lift"><p className="text-muted">{new Date(p.date).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC" })}</p><p className="num mt-1 font-semibold">{inr(p.sales)}</p><p className="num">{p.orders} {p.orders === 1 ? "order" : "orders"}</p></div> : null; }} /></>;
  return (
    <div className="h-72" role="img" aria-label={`${money ? "Sales" : "Orders"} each day. Use the Table button for the figures.`}>
      <ResponsiveContainer width="100%" height="100%">
        {few ? <BarChart data={data} margin={{ top: 8, right: 8 }}>{frame}<Bar dataKey={measure} fill="var(--chart)" radius={[4, 4, 0, 0]} maxBarSize={24} animationDuration={450} /></BarChart>
          : <AreaChart data={data} margin={{ top: 8, right: 8 }}>{frame}<Area dataKey={measure} type="linear" stroke="var(--chart)" strokeWidth={2} strokeLinejoin="round" fill="var(--chart)" fillOpacity={0.1} dot={false} activeDot={{ r: 5, stroke: "var(--bg)", strokeWidth: 2 }} animationDuration={450} /></AreaChart>}
      </ResponsiveContainer>
    </div>
  );
}
