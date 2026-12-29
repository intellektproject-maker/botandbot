"use client";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { toast } from "sonner";
import { useAction, useShop } from "@/components/shop/provider";
import { Badge, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Input, Select } from "@/components/ui/field";
import { api, resetCsrf } from "@/lib/api";
import { dayTime } from "@/lib/format";
import type { Me } from "@/lib/types";
import { Load, Title } from "./load";
import { useLoad } from "./use-load";

type Session = { id: number; device: string; ip: string; since: string; current: boolean };
const Card = ({ title, children }: { title: string; children: React.ReactNode }) => <section className="rounded-lg border p-5 sm:p-6"><h2 className="mb-4 text-lg">{title}</h2>{children}</section>;

export function Security() {
  const { me } = useShop();
  if (!me) return null;
  return <div className="max-w-2xl space-y-6"><Title>Profile and security</Title><Profile me={me} /><Preferences me={me} /><Password me={me} /><TwoStep me={me} /><Sessions /></div>;
}
function Profile({ me }: { me: Me }) {
  const { setMe } = useShop(), { busy, run, error, errorFor } = useAction(), [type, setType] = useState(me.account_type);
  return <Card title="Your details"><form className="grid gap-4 sm:grid-cols-2" onSubmit={async (e) => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)); const u = await run(() => api<Me>("PUT", "/auth/profile", { body: { company_name: "", gstin: "", ...f, phone: f.phone || null } }), { quiet: true }); if (u) { setMe(u); toast.success("Saved"); } }}>
    <Input label="Name" name="name" required defaultValue={me.name} autoComplete="name" error={errorFor("name")} /><Input label="Mobile" name="phone" type="tel" defaultValue={me.phone ?? ""} autoComplete="tel" error={errorFor("phone")} />
    <Select label="I am buying for" name="account_type" required value={type} onChange={(e) => setType(e.target.value)} wrap="sm:col-span-2"><option value="individual">Myself</option><option value="business">A company</option><option value="institution">A school, college or lab</option></Select>
    {type !== "individual" && <><Input label="Organisation" name="company_name" defaultValue={me.company_name} maxLength={160} /><Input label="GSTIN" name="gstin" defaultValue={me.gstin} maxLength={15} className="font-mono uppercase" error={errorFor("gstin")} /></>}
    {error && !error.field && <Notice tone="bad" className="sm:col-span-2">{error.message}</Notice>}<div className="sm:col-span-2"><Button type="submit" busy={busy}>Save</Button></div></form></Card>;
}
function Preferences({ me }: { me: Me }) {
  const { setMe } = useShop(), { run } = useAction(), p = { marketing: false, whatsapp: false, cart_reminders: false, ...me.preferences };
  const set = (k: string) => async (e: React.ChangeEvent<HTMLInputElement>) => { const next = { ...p, [k]: e.target.checked }; const r = await run(() => api<Record<string, boolean>>("PUT", "/auth/preferences", { body: next })); if (r) { setMe({ ...me, preferences: r }); toast.success("Saved"); } };
  return <Card title="Messages from us"><Check label="Offers and new products by email" checked={p.marketing} onChange={set("marketing")} /><Check label="Remind me about items left in my cart" checked={p.cart_reminders} onChange={set("cart_reminders")} /><Check label="Order updates on WhatsApp" hint="Uses your mobile number above." checked={p.whatsapp} onChange={set("whatsapp")} /><p className="mt-2 text-sm text-muted">Emails about your own orders are always sent.</p></Card>;
}
function Password({ me }: { me: Me }) {
  const { busy, run, error } = useAction();
  return <Card title={me.has_password ? "Change password" : "Set a password"}><form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const f = e.currentTarget, d = new FormData(f); if (await run(() => api("POST", "/auth/change-password", { body: { current: d.get("current") ?? "", password: d.get("password") } }), { quiet: true })) { f.reset(); resetCsrf(); toast.success("Password changed. Other devices are signed out."); } }}>{me.has_password && <Input label="Current password" name="current" type="password" required autoComplete="current-password" />}<Input label="New password" name="password" type="password" required minLength={10} maxLength={128} autoComplete="new-password" hint="At least 10 characters." />{error && <Notice tone="bad">{error.message}</Notice>}<Button type="submit" busy={busy}>Save password</Button></form></Card>;
}
function TwoStep({ me }: { me: Me }) {
  const { setMe } = useShop(), { busy, run, error } = useAction(), [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null);
  const submit = (path: string, on: boolean) => async (e: React.FormEvent<HTMLFormElement>) => { e.preventDefault(); const code = new FormData(e.currentTarget).get("code"); if (await run(() => api("POST", path, { body: { code } }), { quiet: true })) { setMe({ ...me, totp_enabled: on }); setSetup(null); resetCsrf(); toast.success(on ? "Two-step sign-in is on" : "Two-step sign-in is off"); } };
  const code = <Input label="6-digit code" name="code" required inputMode="numeric" autoComplete="one-time-code" maxLength={8} className="max-w-48 font-mono" error={error?.message} />;
  return <Card title="Two-step sign-in">{me.totp_enabled ? <form className="space-y-4" onSubmit={submit("/auth/2fa/disable", false)}><Badge tone="ok">On</Badge><p className="text-muted">Enter a code from your app to turn it off.</p>{code}<Button type="submit" variant="outline" busy={busy}>Turn off</Button></form> : setup ? <form className="space-y-4" onSubmit={submit("/auth/2fa/enable", true)}><p>Scan this with an authenticator app, then enter the code it shows.</p><div className="inline-block rounded-lg bg-white p-4"><QRCodeSVG value={setup.uri} size={168} title="Authenticator setup code" /></div><p className="text-sm text-muted">Cannot scan? Type this key: <span className="break-all font-mono text-ink">{setup.secret}</span></p>{code}<Button type="submit" busy={busy}>Turn on</Button></form> : <><p className="mb-4 text-muted">Add a code from your phone to every sign-in.{me.is_staff && " Recommended for everyone on the store team."}</p><Button variant="soft" busy={busy} onClick={async () => { const s = await run(() => api<{ secret: string; uri: string }>("POST", "/auth/2fa/setup")); if (s) setSetup(s); }}>Set up</Button></>}</Card>;
}
function Sessions() {
  const q = useLoad<Session[]>("/auth/sessions"), { run } = useAction();
  const device = (ua: string) => `${/Edg/.test(ua) ? "Edge" : /Firefox/.test(ua) ? "Firefox" : /Chrome/.test(ua) ? "Chrome" : /Safari/.test(ua) ? "Safari" : "Browser"} on ${/Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Windows/.test(ua) ? "Windows" : /Mac/.test(ua) ? "Mac" : /Linux/.test(ua) ? "Linux" : "an unknown device"}`;
  return <Card title="Where you are signed in"><Load q={q}>{(d) => <ul className="divide-y">{d.map((s) => <li key={s.id} className="flex items-center justify-between gap-4 py-3"><div><b>{device(s.device)}</b> {s.current && <Badge tone="ok">This device</Badge>}<p className="text-sm text-muted">Since {dayTime(s.since)}{s.ip && `, ${s.ip}`}</p></div>{!s.current && <Button size="sm" variant="outline" onClick={async () => { await run(() => api("DELETE", `/auth/sessions/${s.id}`)); q.reload(); }}>Sign out</Button>}</li>)}</ul>}</Load></Card>;
}
