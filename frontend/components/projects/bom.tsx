"use client";
import { FileDown, FileUp, ListChecks, Replace, ShoppingCart } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { Picture } from "@/components/shop/bits";
import { useAction, useShop } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/field";
import { Rupees } from "@/components/ui/number";
import { api, download } from "@/lib/api";
import { toLines } from "@/lib/bom";
import { cn, inr, plural } from "@/lib/format";
import type { Card } from "@/lib/types";

const EXAMPLE = "2 x HC-SR04\nESP32 dev board, 1\nTT gear motor x4\n1k resistor";
type Match = { rows: { line: string; qty: number; matches: Card[] }[]; missing: string[] };

export function BomTool() {
  const { busy, run, error } = useAction(), { addMany } = useShop(), out = useRef<HTMLDivElement>(null), [text, setText] = useState(""), [over, setOver] = useState(false), [m, setM] = useState<Match | null>(null), [pick, setPick] = useState<Record<number, number>>({}), [qty, setQty] = useState<Record<number, number>>({});
  const rows = m?.rows.map((r, i) => ({ ...r, i, card: r.matches.find((c) => c.variant_id === (pick[i] ?? r.matches[0].variant_id)), n: qty[i] ?? r.qty })) ?? [], used = rows.filter((r) => r.card && r.n > 0), total = used.reduce((s, r) => s + Number(r.card!.price) * r.n, 0), items = used.map((r) => ({ variant_id: r.card!.variant_id, qty: r.n }));
  const match = async (list: string) => { const r = await run(() => api<Match>("POST", "/bom/match", { body: { text: list } }), { quiet: true }); if (r) { setM(r); setPick({}); setQty({}); if (innerWidth < 1024) setTimeout(() => out.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 60); } };
  const read = async (f?: File | null) => {
    if (!f) return;
    if (/\.(xlsx?|ods|numbers)$/i.test(f.name)) return void toast.error("Save the spreadsheet as CSV first, or copy its rows and paste them here.");
    if (f.size > 300_000) return void toast.error("This file is too large for a parts list.");
    const lines = toLines(await f.text());
    if (!lines.length) return void toast.error("We found no parts in this file.");
    if (lines.length > 60) toast(`Using the first 60 of ${lines.length} lines. Add the rest as a second list.`);
    const list = lines.slice(0, 60).join("\n"); setText(list); void match(list);
  };
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[400px_minmax(0,1fr)] lg:gap-8">
      <form method="post" className="panel space-y-4 p-5 sm:p-6 lg:sticky lg:top-36" onSubmit={(e) => { e.preventDefault(); void match(text); }}>
        <label onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); void read(e.dataTransfer.files[0]); }} className={cn("flex cursor-pointer items-center gap-4 rounded-md border-2 border-dashed p-4 transition focus-within:border-brand hover:border-ink/40", over && "border-brand bg-tile")}>
          <span className="grid size-11 shrink-0 place-items-center rounded-md bg-tile text-link"><FileUp className="size-5" aria-hidden /></span><span><b className="block">Upload a parts list</b><span className="text-sm text-muted">CSV or text, also from KiCad and EasyEDA</span></span><input type="file" accept=".csv,.tsv,.txt,text/csv,text/plain" className="sr-only" onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} />
        </label>
        <Textarea label="Or type your parts, one per line" required rows={9} value={text} onChange={(e) => setText(e.target.value)} className="font-mono text-[length:var(--body)]" placeholder={EXAMPLE} hint="Up to 60 lines. You can paste from a spreadsheet." />
        <Button type="submit" block busy={busy}>Find these parts</Button>{error && <Notice tone="bad">{error.message}</Notice>}
      </form>
      <div ref={out} aria-live="polite" className="scroll-mt-32">{!m ? (
        <div className="panel p-6 sm:p-8"><h2 className="text-xl">Your whole list in one go</h2>
          <ol className="mt-5 grid gap-5 sm:grid-cols-3">{[[ListChecks, "We match each line", "Names, part numbers and values all work."], [Replace, "You check the matches", "Change a part or its quantity where you like."], [ShoppingCart, "Add everything at once", "Or save the list as a PDF with prices."]].map(([I, a, b], i) => { const Icon = I as typeof ListChecks; return <li key={i}><span className="grid size-11 place-items-center rounded-md bg-tile text-link"><Icon className="size-5" strokeWidth={1.8} aria-hidden /></span><b className="mt-3 block">{a as string}</b><p className="mt-1 text-[length:var(--body)] text-muted">{b as string}</p></li>; })}</ol>
          <Button type="button" variant="outline" className="mt-7" busy={busy} onClick={() => { setText(EXAMPLE); void match(EXAMPLE); }}>Try it with an example</Button>
        </div>
      ) : (
        <div className="panel animate-rise overflow-hidden">
          {m.missing.length > 0 && <Notice tone="warn" className="m-4 mb-0">We could not find: {m.missing.join("; ")}. <Link href="/request-quote" className="link">Ask us to source them</Link>.</Notice>}
          <ul className="divide-y">{rows.map((r) => (
            <li key={r.i} className={cn("grid grid-cols-[56px_minmax(0,1fr)_84px] items-center gap-x-4 gap-y-2 p-4 transition-opacity sm:grid-cols-[56px_minmax(0,1fr)_84px_100px]", !r.card && "opacity-60")}>
              {r.card ? <Picture image={r.card.image} alt="" art={r.card.art} className="size-14" sizes="56px" /> : <span className="size-14 rounded-md bg-tile" />}
              <div className="min-w-0"><p className="mb-1 flex flex-wrap items-center gap-x-3 text-sm text-muted"><span className="max-w-full truncate font-mono">{r.line}</span>{r.card && !r.card.in_stock && <span className="font-medium text-bad">Out of stock</span>}</p><select aria-label={`Match for ${r.line}`} value={r.card?.variant_id ?? "0"} onChange={(e) => setPick({ ...pick, [r.i]: Number(e.target.value) })} className="h-11 w-full min-w-0 rounded-md border bg-bg px-2 font-semibold">{r.matches.map((c) => <option key={c.variant_id} value={c.variant_id}>{c.name}{c.in_stock ? "" : " (out of stock)"}</option>)}<option value="0">None of these</option></select></div>
              <input type="number" aria-label={`Quantity for ${r.line}`} min={0} max={10000} value={r.n} onChange={(e) => setQty({ ...qty, [r.i]: Math.max(0, Number(e.target.value) || 0) })} className="num h-11 w-full self-end rounded-md border bg-bg px-3" />
              <b className="num col-span-3 text-right sm:col-span-1 sm:self-end sm:pb-2.5">{r.card ? inr(Number(r.card.price) * r.n) : "–"}</b>
            </li>
          ))}</ul>
          {rows.length > 0 && <div className="sticky bottom-16 flex flex-wrap lg:bottom-0 items-center gap-3 border-t bg-bg p-4"><p className="mr-auto text-muted">{plural(used.length, "part")}<b className="block text-xl text-ink"><Rupees value={total} /></b></p><Button variant="outline" disabled={!items.length} onClick={() => run(() => download("/ai/bom.pdf", "bill-of-materials.pdf", { method: "POST", body: { title: "My parts list", items } }))}><FileDown className="size-4" aria-hidden />PDF</Button><Button busy={busy} disabled={!items.length} onClick={() => run(() => addMany(used.filter((r) => r.card!.in_stock).map((r) => ({ variant_id: r.card!.variant_id, qty: Math.min(r.n, r.card!.stock) }))))}>Add available parts</Button></div>}
        </div>
      )}</div>
    </div>
  );
}
