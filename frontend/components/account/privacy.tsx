"use client";
import { Download } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { useAction, useShop } from "@/components/shop/provider";
import { Badge, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { download, api } from "@/lib/api";
import { dayTime } from "@/lib/format";
import { Load, Title } from "./load";
import { Card, Preferences } from "./security";
import { useLoad } from "./use-load";

type Consent = { purpose: string; granted: boolean; at: string; source: string; notice_version: string };
const NAMES: Record<string, string> = { terms: "Terms and conditions", privacy: "Privacy policy", adult: "I am 18 or older", marketing: "Offers by email", newsletter: "Newsletter", cart_reminders: "Cart reminders", whatsapp: "Order updates on WhatsApp", account: "Keeping an account" };

export function Privacy() {
  const { me } = useShop();
  if (!me) return null;
  return <div className="max-w-2xl space-y-6"><Title>Your data and privacy</Title><p className="text-muted">See what we hold about you, change it, or delete it. The <Link href="/privacy-policy" className="link">privacy policy</Link> explains why we need each detail.</p>
    <Copy password={me.has_password} />
    <Card title="Correct your details"><p>Change your name, mobile and company under <Link href="/account/security" className="link">Profile and security</Link>, and your <Link href="/account/addresses" className="link">addresses</Link> on their own page. For anything else, send a <Link href="/support?topic=privacy" className="link">privacy request</Link>.</p></Card>
    <Preferences me={me} /><History /><Erase password={me.has_password} /></div>;
}
function Copy({ password }: { password: boolean }) {
  const { busy, run, error } = useAction();
  return <Card title="Download your data"><form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const f = e.currentTarget, body = { password: new FormData(f).get("password") ?? "" }; if (await run(async () => { await download("/privacy/export", "my-data.json", { method: "POST", body }); return true; }, { quiet: true })) { f.reset(); toast.success("Your copy is downloaded"); } }}><p className="text-muted">One file with your profile, addresses, orders, messages and consents. Keep it somewhere safe.</p>{password && <Input label="Your password" name="password" type="password" required autoComplete="current-password" error={error?.message} />}{error && !password && <Notice tone="bad">{error.message}</Notice>}<Button type="submit" variant="outline" busy={busy}><Download className="size-4" aria-hidden />Download my data</Button></form></Card>;
}
function History() {
  const q = useLoad<Consent[]>("/privacy/consents");
  return <Card title="What you agreed to"><Load q={q}>{(d) => d.length ? <ul className="divide-y">{d.map((c, i) => <li key={i} className="flex items-center justify-between gap-4 py-2.5"><span>{NAMES[c.purpose] ?? c.purpose}<span className="block text-sm text-muted">{dayTime(c.at)}</span></span><Badge tone={c.granted ? "ok" : "neutral"}>{c.granted ? "Agreed" : "Withdrawn"}</Badge></li>)}</ul> : <p className="text-muted">Nothing is recorded yet.</p>}</Load></Card>;
}
function Erase({ password }: { password: boolean }) {
  const { busy, run, error } = useAction(), [open, setOpen] = useState(false);
  return <Card title="Delete your account"><p className="text-muted">We delete your profile, addresses, saved projects, chats, reward points and preferences. We keep past orders and invoices for 8 years, because tax and company law require it. This cannot be undone.</p>
    {!open ? <Button variant="danger" className="mt-4" onClick={() => setOpen(true)}>Delete my account</Button> : <form method="post" className="mt-4 space-y-4" onSubmit={async (e) => { e.preventDefault(); const f = new FormData(e.currentTarget); if (await run(() => api("POST", "/privacy/erase", { body: { password: f.get("password") ?? "", confirm: f.get("confirm") } }), { quiet: true })) window.location.assign("/"); }}>{password && <Input label="Your password" name="password" type="password" required autoComplete="current-password" />}<Input label="Type DELETE to confirm" name="confirm" required maxLength={20} autoComplete="off" />{error && <Notice tone="bad">{error.message}</Notice>}<div className="flex gap-3"><Button type="submit" variant="danger" busy={busy}>Delete for ever</Button><Button variant="outline" onClick={() => setOpen(false)}>Keep it</Button></div></form>}</Card>;
}
