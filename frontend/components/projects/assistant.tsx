"use client";
import { ArrowUp, Cable, Cpu, IndianRupee, ListChecks, RotateCcw, ShoppingCart } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Mark } from "@/components/art";
import { useAction, useShop } from "@/components/shop/provider";
import { Robot } from "@/components/shop/robot";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cn, inr } from "@/lib/format";
import type { ChatReply } from "@/lib/types";
import { PartList } from "./parts";

type Msg = { me: true; text: string } | ({ me: false } & ChatReply);
const ASK = [
  { icon: ListChecks, name: "Plan a project", q: "What do I need for a line follower robot?" }, { icon: Cable, name: "Check parts together", q: "Is the HC-SR04 safe with an ESP32?" },
  { icon: Cpu, name: "Choose a part", q: "Which motor driver suits two TT gear motors?" }, { icon: IndianRupee, name: "Stay in a budget", q: "Suggest a beginner kit under ₹2,000" },
];

/** The whole assistant page, or with `panel` the same conversation in a side panel. `face` is the picture beside its answers. */
export function Assistant({ panel, face }: { panel?: boolean; face?: string }) {
  const { store, addMany } = useShop(), { busy, run, error } = useAction(), [list, setList] = useState<Msg[]>([]), [text, setText] = useState(""), talk = useRef<string | null>(null), end = useRef<HTMLDivElement>(null), asking = useRef<HTMLParagraphElement>(null), link = useSearchParams().get("q"), q = panel ? null : link, asked = useRef(false);
  const send = async (m: string) => {
    const t = m.trim(); if (!t || busy) return;
    setText(""); setList((l) => [...l, { me: true, text: t }]);
    const r = await run(() => api<ChatReply>("POST", "/ai/chat", { body: { message: t, conversation: talk.current } }), { quiet: true });
    if (r) { talk.current = r.conversation; setList((l) => [...l, { me: false, ...r }]); } else setText(t);
  };
  useEffect(() => { if (!list.length) return; if (panel) asking.current?.scrollIntoView({ block: "start", behavior: "smooth" }); else end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [list, busy, panel]);
  useEffect(() => { if (q && !asked.current) { asked.current = true; void send(q); } });  
  if (!store.assistant.enabled) return <Notice>The assistant is switched off at the moment. <Link href="/support" className="link">Ask our team instead</Link>.</Notice>;
  return (
    <div className={cn("flex flex-col", panel ? "min-h-full" : "min-h-[62dvh]")}>
      <div className="flex-1 space-y-6 pb-6" role="log" aria-live="polite" aria-label="Conversation">
        <Bubble face={face}><p>{store.assistant.greeting}</p>{store.assistant.mode === "catalogue" && <p className="mt-2 text-sm text-muted">I answer from our catalogue and tested projects.</p>}</Bubble>
        {!list.length && !panel && <Robot pose="hello" />}
        {!list.length && <ul className={cn("grid gap-3", !panel && "sm:grid-cols-2 sm:pl-13")}>{ASK.map((a, i) => <li key={a.q} className="animate-rise" style={{ animationDelay: `${80 + i * 60}ms` }}><button type="button" onClick={() => send(a.q)} className="panel group flex h-full w-full items-start gap-3.5 p-4 text-left transition hover:border-ink/30 hover:shadow-lift"><span className="grid size-10 shrink-0 place-items-center rounded-md bg-tile text-link transition-colors group-hover:bg-brand group-hover:text-white"><a.icon className="size-5" strokeWidth={1.8} aria-hidden /></span><span><span className="block text-sm text-muted">{a.name}</span><span className="mt-0.5 block font-medium leading-snug">{a.q}</span></span></button></li>)}</ul>}
        {list.map((m, i) => m.me ? <p key={i} ref={i >= list.length - 2 ? asking : undefined} className="ml-auto w-fit max-w-[85%] animate-rise whitespace-pre-line rounded-lg rounded-br-sm bg-brand px-4 py-3 text-white">{m.text}</p> : (
          <Bubble key={i} face={face}><p className="whitespace-pre-line">{m.text.replace(/\*\*/g, "")}</p>
            {m.bom && m.bom.items.length > 0 && <div className="mt-4 rounded-lg border bg-bg p-4"><PartList items={m.bom.items} /><div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t pt-3"><p>Total <b className="num text-lg">{inr(m.bom.total)}</b></p><Button size="sm" onClick={() => run(() => addMany(m.bom!.items.filter((x) => x.in_stock).map((x) => ({ variant_id: x.variant_id, qty: x.qty }))))}><ShoppingCart className="size-4" aria-hidden />Add available parts</Button></div></div>}
            {m.sources.length > 0 && <p className="mt-3 text-sm text-muted">Based on: {m.sources.map((s, j) => <span key={s.url}>{j > 0 && ", "}{s.url.startsWith("/") ? <Link href={s.url} className="link">{s.title}</Link> : s.title}</span>)}</p>}
            {m.notice && <p className="mt-2 text-sm text-muted">{m.notice}</p>}
          </Bubble>
        ))}
        {busy && <Bubble face={face}><span className="sr-only">Thinking</span><span aria-hidden className="flex gap-1.5 py-2">{[0, 1, 2].map((x) => <i key={x} className="size-2 animate-bounce rounded-full bg-brand" style={{ animationDelay: `${x * 0.13}s` }} />)}</span></Bubble>}
        {error && <Notice tone="bad">{error.message}</Notice>}
        <div ref={end} />
      </div>
      <form method="post" className={cn("sticky rounded-lg border bg-bg p-2 shadow-lift focus-within:border-link", panel ? "bottom-0" : "bottom-3 lg:bottom-4")} onSubmit={(e) => { e.preventDefault(); void send(text); }}>
        <div className="flex items-end gap-2"><label className="sr-only" htmlFor="ask">Your question</label><textarea id="ask" rows={1} value={text} maxLength={1500} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(text); } }} placeholder="Ask about a part or a project" className="field-sizing-content max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 outline-none" />{list.length > 0 && <button type="button" aria-label="Start a new conversation" title="New conversation" onClick={() => { setList([]); talk.current = null; }} className="grid size-11 place-items-center rounded-md text-muted hover:bg-surface"><RotateCcw className="size-5" /></button>}<button type="submit" disabled={busy || !text.trim()} aria-label="Send" className="grid size-11 place-items-center rounded-md bg-brand text-white transition enabled:hover:scale-105 disabled:opacity-40"><ArrowUp className="size-5" /></button></div>
      </form>
      <p className="mt-2 text-center text-sm text-muted">Answers can be wrong. Check the datasheet before you power anything. Please don&rsquo;t share passwords or card details here.</p>
    </div>
  );
}
const Bubble = ({ children, face: own }: { children: React.ReactNode; face?: string }) => { const robot = useShop().store.artwork.pictures["robot-avatar"], face = own ?? robot; return <div className="flex animate-rise gap-3"><span aria-hidden className={cn("mt-1 grid size-10 shrink-0 place-items-center rounded-md border bg-bg")}>{face ? <Image src={face} alt="" width={80} height={80} className="size-full rounded-[inherit] object-cover" /> : <Mark />}</span><div className="min-w-0 max-w-[90%] rounded-lg rounded-tl-sm bg-surface px-4 py-3">{children}</div></div>; };
