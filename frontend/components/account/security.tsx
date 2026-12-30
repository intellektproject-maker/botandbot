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
export const Card = ({ title, children }: { title: string; children: React.ReactNode }) => <section className="rounded-lg border p-5 sm:p-6"><h2 className="mb-4 text-lg">{title}</h2>{children}</section>;

export function Security() {
  const { me } = useShop();
  if (!me) return null;
  return <div className="max-w-2xl space-y-6"><Title>Profile and security</Title><Profile me={me} />{me.phone_codes && <MobileCheck me={me} />}<Email me={me} /><Preferences me={me} /><Password me={me} /><TwoStep me={me} /><Sessions /></div>;
}
function Profile({ me }: { me: Me }) {
  const { setMe } = useShop(), { busy, run, error, errorFor } = useAction(), [type, setType] = useState(me.account_type);
  return <Card title="Your details"><form method="post" className="grid gap-4 sm:grid-cols-2" onSubmit={async (e) => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)); const u = await run(() => api<Me>("PUT", "/auth/profile", { body: { company_name: "", gstin: "", ...f, phone: f.phone || null } }), { quiet: true }); if (u) { setMe(u); toast.success("Saved"); } }}>
    <Input label="Name" name="name" required defaultValue={me.name} autoComplete="name" error={errorFor("name")} /><Input label="Mobile" name="phone" type="tel" defaultValue={me.phone ?? ""} autoComplete="tel" error={errorFor("phone")} />
    <Select label="I am buying for" name="account_type" required value={type} onChange={(e) => setType(e.target.value)} wrap="sm:col-span-2"><option value="individual">Myself</option><option value="business">A company</option><option value="institution">A school, college or lab</option></Select>
    {type !== "individual" && <><Input label="Organisation" name="company_name" defaultValue={me.company_name} maxLength={160} /><Input label="GSTIN" name="gstin" defaultValue={me.gstin} maxLength={15} className="font-mono uppercase" error={errorFor("gstin")} /></>}
    {error && !error.field && <Notice tone="bad" className="sm:col-span-2">{error.message}</Notice>}<div className="sm:col-span-2"><Button type="submit" busy={busy}>Save</Button></div></form></Card>;
}
export function Preferences({ me }: { me: Me }) {
  const { setMe } = useShop(), { run } = useAction(), p = { marketing: false, whatsapp: false, cart_reminders: false, ...me.preferences };
  const set = (k: string) => async (e: React.ChangeEvent<HTMLInputElement>) => { const next = { ...p, [k]: e.target.checked }; const r = await run(() => api<Record<string, boolean>>("PUT", "/auth/preferences", { body: next })); if (r) { setMe({ ...me, preferences: r }); toast.success("Saved"); } };
  return <Card title="Messages from us"><Check label="Offers and new products by email" checked={p.marketing} onChange={set("marketing")} /><Check label="Remind me about items left in my cart" checked={p.cart_reminders} onChange={set("cart_reminders")} /><Check label="Order updates on WhatsApp" hint="Uses your mobile number above." checked={p.whatsapp} onChange={set("whatsapp")} /><p className="mt-2 text-sm text-muted">Emails about your own orders are always sent.</p></Card>;
}
function Password({ me }: { me: Me }) {
  const { busy, run, error } = useAction();
  return <Card title={me.has_password ? "Change password" : "Set a password"}><form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const f = e.currentTarget, d = new FormData(f); if (await run(() => api("POST", "/auth/change-password", { body: { current: d.get("current") ?? "", password: d.get("password") } }), { quiet: true })) { f.reset(); resetCsrf(); toast.success("Password changed. Other devices are signed out."); } }}>{me.has_password && <Input label="Current password" name="current" type="password" required autoComplete="current-password" />}<Input label="New password" name="password" type="password" required minLength={10} maxLength={128} autoComplete="new-password" hint="At least 10 characters." />{error && <Notice tone="bad">{error.message}</Notice>}<Button type="submit" busy={busy}>Save password</Button></form></Card>;
}
function Email({ me }: { me: Me }) {
  const { busy, run, error } = useAction(), [sent, setSent] = useState("");
  return <Card title="Change email">{sent ? <Notice tone="ok">Open the link that we sent to {sent}. Until then, your account keeps {me.email}.</Notice> : <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)); if (await run(() => api("POST", "/auth/email", { body: { password: "", ...f } }), { quiet: true })) setSent(String(f.email)); }}><Input label="New email" name="email" type="email" required autoComplete="email" hint={`Now ${me.email}`} />{me.has_password && <Input label="Your password" name="password" type="password" required autoComplete="current-password" />}{error && <Notice tone="bad">{error.message}</Notice>}<Button type="submit" variant="outline" busy={busy}>Send a link to the new address</Button></form>}</Card>;
}
function MobileCheck({ me }: { me: Me }) {
  const { setMe } = useShop(), { busy, run, error } = useAction(), [phone, setPhone] = useState("");
  if (me.phone && me.phone_verified && !phone) return <Card title="Mobile number"><p>{me.phone} <Badge tone="ok">Confirmed</Badge></p></Card>;
  return <Card title="Confirm your mobile">{phone ? <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const u = await run(() => api<Me>("POST", "/auth/phone/confirm", { body: { code: new FormData(e.currentTarget).get("code") } }), { quiet: true }); if (u) { setMe(u); setPhone(""); toast.success("Your mobile is confirmed"); } }}><p>We sent a code on WhatsApp to {phone}. It works for 10 minutes.</p><Input label="6-digit code" name="code" required inputMode="numeric" autoComplete="one-time-code" maxLength={6} className="max-w-48 font-mono" error={error?.message} /><Button type="submit" busy={busy}>Confirm</Button></form> : <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const n = String(new FormData(e.currentTarget).get("phone")); if (await run(() => api("POST", "/auth/phone/send", { body: { phone: n } }), { quiet: true })) setPhone(n); }}><Input label="Mobile with WhatsApp" name="phone" type="tel" required defaultValue={me.phone ?? ""} autoComplete="tel" error={error?.message} /><Button type="submit" variant="soft" busy={busy}>Send a code</Button></form>}</Card>;
}
/** Shown once. The store keeps only their fingerprints. */
function Codes({ codes, done }: { codes: string[]; done: () => void }) {
  return <div className="space-y-4"><Notice tone="warn">Save these recovery codes now, away from your phone. Each one signs you in once if you lose the phone. We cannot show them again.</Notice><ul className="grid grid-cols-2 gap-2 rounded-lg bg-surface p-4 font-mono">{codes.map((c) => <li key={c}>{c}</li>)}</ul><div className="flex gap-3"><Button variant="outline" onClick={() => void navigator.clipboard.writeText(codes.join("\n")).then(() => toast.success("Copied"), () => toast.error("Please copy them by hand."))}>Copy all</Button><Button onClick={done}>I saved them</Button></div></div>;
}
export function TwoStep({ me }: { me: Me }) {
  const { setMe } = useShop(), { busy, run, error } = useAction(), [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null), [codes, setCodes] = useState<string[] | null>(null), [act, setAct] = useState<"" | "off" | "codes">("");
  const submit = (path: string) => async (e: React.FormEvent<HTMLFormElement>) => { e.preventDefault(); const code = new FormData(e.currentTarget).get("code"), r = await run(() => api<{ recovery_codes?: string[] }>("POST", path, { body: { code } }), { quiet: true }); if (!r) return; setSetup(null); setAct(""); resetCsrf(); if (r.recovery_codes) setCodes(r.recovery_codes); else { setMe({ ...me, totp_enabled: false, two_step_needed: me.is_staff }); toast.success("Two-step sign-in is off"); } };
  if (codes) return <Card title="Your recovery codes"><Codes codes={codes} done={() => { setCodes(null); setMe({ ...me, totp_enabled: true, two_step_needed: false, recovery_codes_left: codes.length }); }} /></Card>;
  const code = <Input label="6-digit code" name="code" required inputMode="numeric" autoComplete="one-time-code" maxLength={8} className="max-w-48 font-mono" error={error?.message} />;
  return <Card title="Two-step sign-in">{me.totp_enabled ? <div className="space-y-4"><p><Badge tone="ok">On</Badge> <span className="text-muted">You have {me.recovery_codes_left} recovery codes left.</span></p>{act ? <form method="post" className="space-y-4" onSubmit={submit(act === "off" ? "/auth/2fa/disable" : "/auth/2fa/recovery-codes")}><p>{act === "off" ? me.is_staff ? "The admin stays closed until you turn it on again." : "Your account will ask only for the password." : "The old codes stop working."}</p>{code}<div className="flex gap-3"><Button type="submit" variant={act === "off" ? "danger" : "primary"} busy={busy}>{act === "off" ? "Turn off" : "Make new codes"}</Button><Button variant="ghost" onClick={() => setAct("")}>Back</Button></div></form> : <div className="flex flex-wrap gap-3"><Button variant="outline" onClick={() => setAct("codes")}>New recovery codes</Button><Button variant="ghost" onClick={() => setAct("off")}>Turn off</Button></div>}</div> : setup ? <form method="post" className="space-y-4" onSubmit={submit("/auth/2fa/enable")}><p>Scan this with an authenticator app, then enter the code it shows.</p><div className="inline-block rounded-lg bg-white p-4"><QRCodeSVG value={setup.uri} size={168} title="Authenticator setup code" /></div><p className="text-sm text-muted">Cannot scan? Type this key: <span className="break-all font-mono text-ink">{setup.secret}</span></p>{code}<Button type="submit" busy={busy}>Turn on</Button></form> : <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const s = await run(() => api<{ secret: string; uri: string }>("POST", "/auth/2fa/setup", { body: { password: new FormData(e.currentTarget).get("password") ?? "" } }), { quiet: true }); if (s) setSetup(s); }}><p className="text-muted">Add a code from your phone to every sign-in.{me.is_staff && " Everyone on the store team needs it."}</p>{me.has_password && <Input label="Your password" name="password" type="password" required autoComplete="current-password" error={error?.message} />}{error && !me.has_password && <Notice tone="bad">{error.message}</Notice>}<Button type="submit" busy={busy}>Set up</Button></form>}</Card>;
}
function Sessions() {
  const q = useLoad<Session[]>("/auth/sessions"), { run } = useAction();
  const device = (ua: string) => `${/Edg/.test(ua) ? "Edge" : /Firefox/.test(ua) ? "Firefox" : /Chrome/.test(ua) ? "Chrome" : /Safari/.test(ua) ? "Safari" : "Browser"} on ${/Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Windows/.test(ua) ? "Windows" : /Mac/.test(ua) ? "Mac" : /Linux/.test(ua) ? "Linux" : "an unknown device"}`;
  return <Card title="Where you are signed in"><Load q={q}>{(d) => <ul className="divide-y">{d.map((s) => <li key={s.id} className="flex items-center justify-between gap-4 py-3"><div><b>{device(s.device)}</b> {s.current && <Badge tone="ok">This device</Badge>}<p className="text-sm text-muted">Since {dayTime(s.since)}{s.ip && `, ${s.ip}`}</p></div>{!s.current && <Button size="sm" variant="outline" onClick={async () => { await run(() => api("DELETE", `/auth/sessions/${s.id}`)); q.reload(); }}>Sign out</Button>}</li>)}</ul>}</Load></Card>;
}
