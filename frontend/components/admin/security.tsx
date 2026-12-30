"use client";
import { CircleCheck, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { useLoad } from "@/components/account/use-load";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { dayTime, plural, titleCase } from "@/lib/format";
import { useCan } from "./shell";
import { Confirm, List, Page, Panel, Status } from "./ui";

type Event = { id: number; at: string; kind: string; level: "info" | "warn" | "high"; ip: string; who: string; path: string; detail: string };
type Info = { controls: { name: string; ok: boolean; detail: string }[]; today: Record<string, number> };
const NAMES: Record<string, string> = { sign_in_failed: "Wrong email or password", code_failed: "Wrong two-step code", password_check_failed: "Wrong password on a sensitive change", rate_limited: "Too many requests", forbidden: "Asked for something not allowed", csrf_failed: "Request without a valid page token", bad_origin: "Request from another website", bad_signature: "Forged payment or courier message", bad_token: "Expired or used link", not_human: "Failed the robot check", data_copied: "Customer downloaded their data", customer_data_copied: "Staff downloaded customer data" };

export function SecurityLog() {
  const can = useCan(), q = useLoad<Info>("/admin/security"), [v, setV] = useState(0), today = Object.entries(q.data?.today ?? {}).sort((a, b) => b[1] - a[1]);
  return <Page title="Security" sub="Failed sign-ins, refused requests and changes of access. Entries stay for 400 days." actions={can("staff.manage") && <Confirm danger variant="danger" label="Sign everyone out" title="Sign everyone out?" yes="Sign everyone out" onYes={async () => { const r = await api<{ sessions: number }>("POST", "/admin/security/sign-out-everyone"); toast.success(`${plural(r.sessions, "session")} ended`); window.location.assign("/login?next=/admin/security"); }}>Use this if you think that someone got in. Every customer and staff member, including you, has to sign in again. Carts and orders are safe.</Confirm>}>
    <div className="mb-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Panel title="Protection"><ul className="space-y-3">{(q.data?.controls ?? []).map((c) => <li key={c.name} className="flex gap-3">{c.ok ? <CircleCheck className="mt-0.5 size-5 shrink-0 text-ok" aria-label="On" /> : <TriangleAlert className="mt-0.5 size-5 shrink-0 text-warn" aria-label="Needs you" />}<span><b className="font-medium">{c.name}</b><span className="block text-sm text-muted">{c.detail}</span></span></li>)}</ul></Panel>
      <Panel title="Last 24 hours">{today.length ? <ul className="divide-y">{today.slice(0, 7).map(([k, n]) => <li key={k} className="flex justify-between gap-4 py-2"><span>{NAMES[k] ?? titleCase(k)}</span><span className="num font-medium">{n}</span></li>)}</ul> : <p className="text-muted">Nothing unusual.</p>}</Panel>
    </div>
    <List<Event> path="/admin/security" version={v} empty="Nothing here." filters={[{ key: "level", label: "Show", options: [["", "Everything"], ["high", "Serious"], ["warn", "Worth a look"], ["info", "Ordinary"]] }]} cols={[
      { head: "When", cell: (e) => <span className="num text-muted">{dayTime(e.at)}</span> }, { head: "What", wide: true, cell: (e) => <><span className="font-medium">{NAMES[e.kind] ?? titleCase(e.kind)}</span>{e.detail && <span className="block text-sm text-muted">{e.detail}</span>}</> }, { head: "Level", cell: (e) => <Status v={{ high: "rejected", warn: "pending", info: "draft" }[e.level]} label={{ high: "Serious", warn: "Worth a look", info: "Ordinary" }[e.level]} /> },
      { head: "Who", cell: (e) => e.who || "Visitor" }, { head: "Address", cell: (e) => <span className="font-mono text-sm">{e.ip}</span> }, { head: "Page", cell: (e) => <span className="break-all font-mono text-sm">{e.path}</span> }]} />
    <div className="mt-3 text-right"><Button size="sm" variant="ghost" onClick={() => { q.reload(); setV((x) => x + 1); }}>Refresh</Button></div></Page>;
}
