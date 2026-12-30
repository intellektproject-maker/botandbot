"use client";
import { Headset, RotateCcw, UserRound } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useAction } from "@/components/shop/provider";
import { Badge, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { plural } from "@/lib/format";
import type { Order } from "@/lib/types";
import { orderTone, Progress } from "./order-view";

export function Track({ number }: { number: string }) {
  const { busy, run, error } = useAction(), [o, setO] = useState<Order | null>(null);
  return (
    <>
      <div className="panel grid overflow-hidden md:grid-cols-[minmax(0,1fr)_320px]">
        <form method="post" className="space-y-4 p-5 sm:p-8" onSubmit={async (e) => { e.preventDefault(); const f = new FormData(e.currentTarget); setO(null); const r = await run(() => api<Order>("POST", "/orders/track", { body: { number: f.get("number"), email: f.get("email") } }), { quiet: true }); if (r) setO(r); }}>
          <Input label="Order number" name="number" required defaultValue={number} className="font-mono uppercase" placeholder="BB-000000-XXXXXX" maxLength={30} hint="It is in the subject of your confirmation email." /><Input label="Email" name="email" type="email" required autoComplete="email" hint="The one you gave at checkout." />
          {error && <Notice tone="bad">{error.message}</Notice>}
          <Button type="submit" size="lg" busy={busy} className="w-full sm:w-auto">Track order</Button>
        </form>
        <ul className="space-y-4 border-t bg-surface p-5 text-[length:var(--body)] sm:p-8 md:border-l md:border-t-0">
          {[["Have an account?", <Link key="a" href="/account/orders" className="link">See all your orders</Link>, UserRound], ["Cannot find the number?", <Link key="b" href="/support" className="link">Ask us to look it up</Link>, Headset], ["Something wrong with a parcel?", <Link key="c" href="/cancellation-refund-policy" className="link">Read about returns and refunds</Link>, RotateCcw]].map(([q, a, Icon], i) => { const I = Icon as typeof UserRound; return <li key={i} className="flex gap-3.5"><span className="grid size-10 shrink-0 place-items-center rounded-md border bg-bg text-link"><I className="size-5" strokeWidth={1.8} aria-hidden /></span><span><b className="block">{q as string}</b>{a as React.ReactNode}</span></li>; })}
        </ul>
      </div>
      <div aria-live="polite" className="mt-6">
        {o && <div className="animate-rise"><p className="mb-4 flex flex-wrap items-center gap-3"><b className="font-mono text-lg">{o.number}</b><Badge tone={orderTone(o.status)}>{o.status_label}</Badge><span className="text-muted">{plural(o.item_count, "item")}</span></p><Progress status={o.status} timeline={o.timeline} shipments={o.shipments} /></div>}
      </div>
    </>
  );
}
