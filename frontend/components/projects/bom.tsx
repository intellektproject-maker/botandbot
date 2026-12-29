"use client";
import Link from "next/link";
import { useState } from "react";
import { useAction, useShop } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/field";
import { api, download } from "@/lib/api";
import { inr, plural } from "@/lib/format";
import type { Card } from "@/lib/types";

type Match = { rows: { line: string; qty: number; matches: Card[] }[]; missing: string[] };

export function BomTool() {
  const { busy, run, error } = useAction(), { addMany } = useShop(), [text, setText] = useState(""), [m, setM] = useState<Match | null>(null), [pick, setPick] = useState<Record<number, number>>({}), [qty, setQty] = useState<Record<number, number>>({});
  const rows = m?.rows.map((r, i) => ({ ...r, i, card: r.matches.find((c) => c.variant_id === (pick[i] ?? r.matches[0].variant_id)), n: qty[i] ?? r.qty })) ?? [], used = rows.filter((r) => r.card && r.n > 0), total = used.reduce((s, r) => s + Number(r.card!.price) * r.n, 0), items = used.map((r) => ({ variant_id: r.card!.variant_id, qty: r.n }));
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[380px_1fr]">
      <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const r = await run(() => api<Match>("POST", "/bom/match", { body: { text } }), { quiet: true }); if (r) { setM(r); setPick({}); setQty({}); } }}>
        <Textarea label="Your parts, one per line" required rows={11} value={text} onChange={(e) => setText(e.target.value)} className="font-mono text-[15px]" placeholder={"2 x HC-SR04\nESP32 dev board, 1\nTT gear motor x4\n1k resistor"} hint="Up to 60 lines. You can paste from a spreadsheet." />
        <Button type="submit" block busy={busy}>Find these parts</Button>{error && <Notice tone="bad">{error.message}</Notice>}
      </form>
      <div aria-live="polite">{!m ? <p className="rounded-xl bg-surface p-8 text-muted">Matches appear here. You can change a match or its quantity before you add it to your cart.</p> : <>
        {m.missing.length > 0 && <Notice tone="warn" className="mb-4">We could not find: {m.missing.join("; ")}. <Link href="/request-quote" className="link">Ask us to source them</Link>.</Notice>}
        <ul className="divide-y">{rows.map((r) => <li key={r.i} className="grid items-center gap-3 py-3 sm:grid-cols-[1fr_1.4fr_84px_100px]"><span className="font-mono text-sm text-muted">{r.line}</span><select aria-label={`Match for ${r.line}`} value={r.card?.variant_id ?? ""} onChange={(e) => setPick({ ...pick, [r.i]: Number(e.target.value) })} className="h-11 w-full min-w-0 rounded-md border bg-bg px-2 font-semibold">{r.matches.map((c) => <option key={c.variant_id} value={c.variant_id}>{c.name}{c.in_stock ? "" : " (out of stock)"}</option>)}<option value="0">None of these</option></select><input type="number" aria-label={`Quantity for ${r.line}`} min={0} max={10000} value={r.n} onChange={(e) => setQty({ ...qty, [r.i]: Math.max(0, Number(e.target.value) || 0) })} className="num h-11 w-full rounded-md border bg-bg px-3" /><b className="num sm:text-right">{r.card ? inr(Number(r.card.price) * r.n) : "–"}</b></li>)}</ul>
        {rows.length > 0 && <div className="mt-4 flex flex-wrap items-center gap-3 border-t pt-4"><p className="flex-1">{plural(used.length, "part")}, <b className="num text-xl">{inr(total)}</b></p><Button variant="outline" disabled={!items.length} onClick={() => run(() => download("/ai/bom.pdf", "bill-of-materials.pdf", { method: "POST", body: { title: "My parts list", items } }))}>PDF</Button><Button busy={busy} disabled={!items.length} onClick={() => run(() => addMany(used.filter((r) => r.card!.in_stock).map((r) => ({ variant_id: r.card!.variant_id, qty: Math.min(r.n, r.card!.stock) }))))}>Add available parts</Button></div>}
      </>}</div>
    </div>
  );
}
