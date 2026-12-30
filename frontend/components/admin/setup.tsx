"use client";
import { ArrowRight, CircleAlert, CircleCheck, CircleDashed } from "lucide-react";
import Link from "next/link";
import { Load } from "@/components/account/load";
import { useLoad } from "@/components/account/use-load";
import { useAction } from "@/components/shop/provider";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cn } from "@/lib/format";
import { useCan } from "./shell";
import { Page, Panel } from "./ui";

type SetupInfo = { integrations: { name: string; state: string; ok: boolean; detail: string }[]; tasks: { key?: string; label: string; done: boolean; link: string }[] };
export function Setup() {
  const q = useLoad<SetupInfo>("/admin/setup"), can = useCan(), { run } = useAction();
  const tick = (d: SetupInfo, key: string) => run(async () => { const on = d.tasks.filter((t) => t.key && t.done !== (t.key === key)).map((t) => t.key); await api("PUT", "/admin/settings/launch", { body: { ticked: on } }); q.reload(); });
  return (
    <Page title="Launch checklist" sub="What is connected and what still needs you before real customers can order.">
      <Load q={q}>{(d) => { const done = d.tasks.filter((t) => t.done).length; return (
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[1.2fr_1fr]">
          <Panel title="Your tasks" action={<span className="num text-sm text-muted">{done} of {d.tasks.length} done</span>}>
            <div className="mb-4 h-2 overflow-hidden rounded-sm bg-tile" role="progressbar" aria-valuenow={done} aria-valuemin={0} aria-valuemax={d.tasks.length} aria-label="Tasks done"><div className="h-full bg-brand" style={{ width: `${(done / d.tasks.length) * 100}%` }} /></div>
            <ul className="divide-y">{d.tasks.map((t) => <li key={t.label} className="flex items-center gap-3"><Link href={t.link} className="group flex min-h-13 flex-1 items-center gap-3 py-2.5 hover:text-link">{t.done ? <CircleCheck className="size-5 shrink-0 text-ok" aria-label="Done" /> : <CircleDashed className="size-5 shrink-0 text-muted" aria-label="To do" />}<span className={cn("flex-1", t.done && "text-muted")}>{t.label}</span><ArrowRight className="size-4 text-muted transition-transform group-hover:translate-x-1" aria-hidden /></Link>{t.key && can("settings.manage") && <Button size="sm" variant="ghost" onClick={() => void tick(d, t.key!)}>{t.done ? "Undo" : "Mark done"}<span className="sr-only">: {t.label}</span></Button>}</li>)}</ul>
          </Panel>
          <Panel title="Connections">
            <ul className="divide-y">{d.integrations.map((i) => <li key={i.name} className="flex gap-3 py-3">{i.ok ? <CircleCheck className="mt-0.5 size-5 shrink-0 text-ok" aria-hidden /> : <CircleAlert className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden />}<div className="min-w-0"><p className="font-medium">{i.name}<span className="ml-2 font-normal text-muted">{i.state}</span></p><p className="text-sm text-muted">{i.detail}</p></div></li>)}</ul>
            <p className="mt-4 border-t pt-4 text-sm text-muted">Keys and passwords are added as variables where the store is hosted, never on this page. The deployment guide lists each one.</p>
          </Panel>
        </div>); }}</Load>
    </Page>
  );
}
