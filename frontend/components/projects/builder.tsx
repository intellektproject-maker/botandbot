"use client";
import Image from "next/image";
import Link from "next/link";
import { Sparkles, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ProductArt, studio } from "@/components/art";
import { useAction } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, inr, plural } from "@/lib/format";
import type { Check, Connection, MissingPart, Part, ProjectCard, Resource } from "@/lib/types";
import { Checks, Resources, Wiring } from "./details";
import { PartsPicker } from "./kit-list";

type Plan = { mode: string; template: string | null; title: string; overview: string; required: Part[]; optional: Part[]; total: string; budget: { budget: string; within: boolean; difference: string } | null; owned_removed: string[]; connections: Connection[]; resources: Resource[]; notes: string[]; missing: MissingPart[]; checks: Check[] };
const BOARDS = ["Arduino Uno", "Arduino Nano", "ESP32", "ESP8266", "Raspberry Pi", "Raspberry Pi Pico", "STM32"];

export function Builder({ templates }: { templates: ProjectCard[] }) {
  const q = useSearchParams(), router = useRouter(), { busy, run, error } = useAction(), [plan, setPlan] = useState<Plan | null>(null), [n, setN] = useState(0), [owned, setOwned] = useState<string[]>([]), [typing, setTyping] = useState(""), out = useRef<HTMLDivElement>(null), form = useRef<HTMLFormElement>(null), started = useRef(false);
  const build = async (body: Record<string, unknown>) => { const p = await run(() => api<Plan>("POST", "/ai/project", { body }), { quiet: true }); if (p) { setPlan(p); setN((x) => x + 1); setTimeout(() => { out.current?.focus({ preventScroll: true }); out.current?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); }, 60); } };
  const read = (template: string | null = null) => { const f = new FormData(form.current!); return { name: template ? "" : f.get("name"), requirements: template ? "" : f.get("requirements"), budget: f.get("budget") || null, skill: f.get("skill"), controller: f.get("controller"), owned, template }; };
  useEffect(() => { const t = q.get("template"), idea = q.get("idea"); if (started.current || (!t && !idea)) return; started.current = true; void build(t ? read(t) : { ...read(), name: idea }); });  
  const addOwned = () => { const x = typing.split(",").map((s) => s.trim()).filter((s) => s && !owned.includes(s)); if (x.length) setOwned([...owned, ...x].slice(0, 30)); setTyping(""); };
  return (
    <>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-8 lg:grid-cols-2 lg:gap-10">
        <form method="post" ref={form} className="panel space-y-4 p-5 sm:p-7 lg:sticky lg:top-36" onSubmit={(e) => { e.preventDefault(); void build(read()); }}>
          <Input label="What do you want to build?" name="name" required minLength={3} maxLength={160} defaultValue={q.get("idea") ?? ""} placeholder="A robot that follows my hand" />
          <Textarea label="What should it do?" name="requirements" rows={3} maxLength={2000} placeholder="Size, sensors, battery or indoor use, anything that matters" />
          <div className="grid gap-4 sm:grid-cols-3"><Input label="Budget (₹)" name="budget" inputMode="decimal" pattern="\d+(\.\d{1,2})?" placeholder="2500" /><Select label="Your level" name="skill" required><option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option></Select><Select label="Controller" name="controller"><option value="">Any</option>{BOARDS.map((b) => <option key={b}>{b}</option>)}</Select></div>
          <div><Input label="Parts you already have" value={typing} onChange={(e) => setTyping(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addOwned(); } }} onBlur={addOwned} hint="Press Enter after each part. We leave them out of the list." placeholder="Breadboard" />{owned.length > 0 && <ul className="mt-2 flex flex-wrap gap-2">{owned.map((o) => <li key={o}><button type="button" onClick={() => setOwned(owned.filter((x) => x !== o))} className="inline-flex min-h-8 items-center gap-1.5 rounded-full bg-tile px-3 text-sm font-semibold">{o}<X className="size-3.5" aria-label="Remove" /></button></li>)}</ul>}</div>
          {error && <Notice tone="bad">{error.message}</Notice>}
          <Button type="submit" size="lg" block busy={busy}><Sparkles className="size-5" aria-hidden />Plan my project</Button>
        </form>
        <div><h2 className="mb-4 text-xl">Or start from a tested build</h2><ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">{templates.map((t) => <li key={t.slug}><button type="button" disabled={busy} onClick={() => { router.replace(`/project-builder?template=${t.slug}`, { scroll: false }); started.current = true; void build(read(t.slug)); }} className={cn("card group panel h-full w-full overflow-hidden text-left transition hover:border-ink/25 hover:shadow-lift", plan?.template === t.slug && "ring-2 ring-brand")}><span className="relative block aspect-[4/3] overflow-hidden bg-tile"><Image src={t.image || studio(t.art)} alt="" fill sizes="220px" className={cn("shot", t.image ? "object-cover" : "object-contain")} /></span><span className="block p-3"><span className="block text-[length:var(--body)] font-semibold leading-snug">{t.title}</span><span className="num text-sm text-muted">{t.complete ? inr(t.cost) : plural(t.part_count, "part")}</span></span></button></li>)}</ul></div>
      </div>
      {busy && !plan && <div role="status" className="py-14 text-center"><div className="mx-auto w-32 animate-drift"><ProductArt name="kit-arduino" /></div><p className="mt-3 font-semibold">Picking parts that work together…</p></div>}
      {plan && (
        <div ref={out} tabIndex={-1} className={cn("mt-14 scroll-mt-36 outline-none transition-opacity", busy && "opacity-50")} aria-live="polite">
          <h2 className="text-3xl">{plan.title}</h2><p className="mt-3 max-w-3xl whitespace-pre-line text-muted">{plan.overview.replace(/\*\*/g, "")}</p>
          <div className="mt-4 space-y-2">
            {plan.budget && !plan.missing.some((x) => !x.is_optional) && <Notice tone={plan.budget.within ? "ok" : "warn"}>{plan.budget.within ? `Within your budget, with ${inr(plan.budget.difference)} left.` : `The required parts cost ${inr(plan.budget.difference)} more than your budget. Replace a part or remove one you can do without.`}</Notice>}
            {plan.mode === "search" && <Notice tone="warn">This is a list of matching parts, not a tested design. <Link href="/request-quote?kind=custom_kit" className="link">Ask our team</Link> to plan it with you.</Notice>}
            {plan.mode === "ai" && <Notice>AI wrote this plan. Prices and stock come from our catalogue. Check the wiring against each datasheet before you power it.</Notice>}
            {plan.owned_removed.length > 0 && <Notice>Left out because you have them: {plan.owned_removed.join(", ")}.</Notice>}{plan.notes.map((x) => <Notice key={x}>{x}</Notice>)}
          </div>
          <div className="mt-8 grid items-start gap-12 lg:grid-cols-[1.15fr_1fr]"><PartsPicker key={n} title={plan.title} required={plan.required} optional={plan.optional} missing={plan.missing} inputs={{ template: plan.template ?? "", overview: plan.overview.slice(0, 600) }} /><div className="space-y-10"><Checks items={plan.checks} /><Wiring items={plan.connections} /><Resources items={plan.resources} /></div></div>
        </div>
      )}
    </>
  );
}
