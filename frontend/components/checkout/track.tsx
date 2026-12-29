"use client";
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
      <form className="grid items-end gap-4 sm:grid-cols-[1fr_1fr_auto]" onSubmit={async (e) => { e.preventDefault(); const f = new FormData(e.currentTarget); setO(null); const r = await run(() => api<Order>("POST", "/orders/track", { body: { number: f.get("number"), email: f.get("email") } }), { quiet: true }); if (r) setO(r); }}>
        <Input label="Order number" name="number" required defaultValue={number} className="font-mono uppercase" placeholder="BB-000000-XXXXXX" maxLength={30} /><Input label="Email" name="email" type="email" required autoComplete="email" /><Button type="submit" busy={busy}>Track</Button>
      </form>
      <div aria-live="polite" className="mt-6">
        {error && <Notice tone="bad">{error.message}</Notice>}
        {o && <div><p className="mb-6 flex flex-wrap items-center gap-3"><b className="font-mono text-lg">{o.number}</b><Badge tone={orderTone(o.status)}>{o.status_label}</Badge><span className="text-muted">{plural(o.item_count, "item")}</span></p><Progress status={o.status} timeline={o.timeline} shipments={o.shipments} /></div>}
      </div>
      <p className="mt-8 text-muted">Have an account? <Link href="/account/orders" className="link">See all your orders</Link></p>
    </>
  );
}
