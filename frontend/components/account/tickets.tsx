"use client";
import Link from "next/link";
import { ProductArt } from "@/components/art";
import { useAction } from "@/components/shop/provider";
import { Badge, Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, dayTime, titleCase } from "@/lib/format";
import type { Ticket } from "@/lib/types";
import { Load, Title } from "./load";
import { useLoad } from "./use-load";

export function Tickets() {
  const q = useLoad<Ticket[]>("/support/tickets");
  return <><Title action={<Button asChild><Link href="/support">Ask for help</Link></Button>}>Support tickets</Title><Load q={q}>{(d) => d.length ? <div className="space-y-4">{d.map((t) => <One key={t.id} t={t} put={(x) => q.setData(d.map((o) => (o.id === x.id ? x : o)))} />)}</div> : <Empty title="No tickets" art={<span className="block size-36"><ProductArt name="robot" /></span>}>Questions you send us while signed in are kept here.</Empty>}</Load></>;
}
function One({ t, put }: { t: Ticket; put: (t: Ticket) => void }) {
  const { busy, run } = useAction();
  return <details className="group rounded-lg border"><summary className="flex cursor-pointer flex-wrap items-center gap-3 p-5"><b className="flex-1">{t.subject}</b><span className="font-mono text-sm text-muted">{t.number}</span><Badge tone={t.status === "waiting" ? "warn" : t.status === "resolved" ? "ok" : "neutral"}>{titleCase(t.status)}</Badge></summary><div className="border-t p-5"><ol className="space-y-3">{t.messages.map((m, i) => <li key={i} className={cn("max-w-[85%] rounded-lg px-4 py-3", m.from_staff ? "bg-tile" : "ml-auto bg-surface")}><p className="whitespace-pre-line">{m.body}</p><p className="mt-1 text-sm text-muted">{m.from_staff ? "Our team" : "You"}, {dayTime(m.at)}</p></li>)}</ol><form method="post" className="mt-4 space-y-3" onSubmit={async (e) => { e.preventDefault(); const f = e.currentTarget, r = await run(() => api<Ticket>("POST", `/support/tickets/${t.id}/reply`, { body: { message: new FormData(f).get("message") } })); if (r) { put(r); f.reset(); } }}><Textarea label="Reply" name="message" required rows={3} maxLength={4000} /><Button type="submit" size="sm" busy={busy}>Send reply</Button></form></div></details>;
}
