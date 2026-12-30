"use client";
import Image from "next/image";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAction, useShop } from "@/components/shop/provider";
import { Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Check, Input } from "@/components/ui/field";
import { useHuman } from "@/components/ui/human";
import { api, resetCsrf } from "@/lib/api";
import { safeNext } from "@/lib/format";
import type { Me } from "@/lib/types";

function Frame({ title, sub, children }: { title: string; sub?: React.ReactNode; children: React.ReactNode }) {
  const { store } = useShop();
  return <div className="wrap max-w-6xl py-8 lg:py-12"><div className="panel grid overflow-hidden lg:grid-cols-2"><div className="relative hidden min-h-[560px] overflow-hidden bg-navy lg:block"><Image src={store.artwork.pictures["page-sign-in"] || store.home.builder_image} alt="" fill sizes="560px" className="object-cover" /><p className="display absolute inset-x-0 bottom-0 bg-linear-to-t from-[#070d19] to-transparent p-8 pt-24 text-2xl text-white">Addresses, invoices, reward points and saved projects in one place.</p></div><div className="mx-auto flex w-full max-w-md flex-col justify-center px-5 py-10 sm:px-6"><h1 className="text-3xl">{title}</h1>{sub && <p className="mt-2 text-muted">{sub}</p>}<div className="mt-6 space-y-5">{children}</div></div></div></div>;
}
const Google = ({ next, agreed }: { next: string; agreed?: boolean }) => {
  const { googleEnabled } = useShop();
  if (!googleEnabled) return null;
  const start = `/api/v1/auth/google/start${agreed ? "?agree=true" : ""}`; // a full page load on purpose: the API redirects to Google
  // eslint-disable-next-line @next/next/no-html-link-for-pages
  return <><Button asChild block variant="outline"><a href={start} onClick={() => { try { sessionStorage.setItem("next", next); } catch { /* not available */ } }}><svg viewBox="0 0 24 24" className="size-5" aria-hidden><path fill="#4285F4" d="M22.5 12.2c0-.7-.1-1.4-.2-2H12v3.9h5.9a5 5 0 0 1-2.2 3.3v2.7h3.5c2.1-1.9 3.3-4.7 3.3-7.9z" /><path fill="#34A853" d="M12 23c3 0 5.4-1 7.2-2.7l-3.5-2.7a6.6 6.6 0 0 1-9.8-3.5H2.3v2.8A11 11 0 0 0 12 23z" /><path fill="#FBBC05" d="M5.9 14.1a6.600 6.600 0 0 1 0-4.200V7.100H2.300a11 11 0 0 0 0 9.800z" /><path fill="#EA4335" d="M12 5.400c1.600 0 3.100.6 4.200 1.600l3.100-3.100A11 11 0 0 0 2.300 7.100l3.600 2.800A6.600 6.600 0 0 1 12 5.400z" /></svg>Continue with Google</a></Button>{agreed === undefined && <p className="text-center text-sm text-muted">or use your email</p>}</>;
};
/** A full page load makes sure that nothing from the earlier session stays in memory. */
const enter = (u: Me, next: string) => { resetCsrf(); window.location.assign(u.is_staff && next === "/account" ? "/admin" : next); };

export function Login() {
  const q = useSearchParams(), next = safeNext(q.get("next")), { busy, run, error, errorFor } = useAction(), [mfa, setMfa] = useState(false), bad = q.get("error");
  const submit = async (e: React.FormEvent<HTMLFormElement>) => { e.preventDefault(); const f = new FormData(e.currentTarget); const u = await run(() => api<Me>("POST", "/auth/login", { body: { email: f.get("email"), password: f.get("password"), code: f.get("code") ?? "" } }), { quiet: true }); if (u) enter(u, next); };
  const needs = mfa || error?.code === "mfa_required";
  return (
    <Frame title="Sign in" sub={<>New here? <Link className="link" href={`/register?next=${encodeURIComponent(next)}`}>Create an account</Link></>}>
      {bad && !error && <Notice tone="warn">{bad === "use_password" ? "This email already has a password. Sign in with it first." : "Google sign-in did not finish. Please try again."}</Notice>}
      <Google next={next} />
      <form method="post" onSubmit={(e) => { if (needs) setMfa(true); void submit(e); }} className="space-y-4">
        <Input label="Email" name="email" type="email" required autoComplete="email" error={errorFor("email")} />
        <Input label="Password" name="password" type="password" required autoComplete="current-password" />
        {needs && <Input label="Code from your authenticator app" name="code" required autoFocus autoComplete="one-time-code" minLength={6} maxLength={12} hint="No phone with you? Use one of your recovery codes." />}
        {error && !error.field && <Notice tone={error.code === "mfa_required" ? "neutral" : "bad"}>{error.message}</Notice>}
        <Button type="submit" block size="lg" busy={busy}>Sign in</Button><Link href="/forgot-password" className="link inline-block min-h-[24px]">Forgot your password?</Link>
      </form>
    </Frame>
  );
}

export function SignUp() {
  const q = useSearchParams(), next = safeNext(q.get("next")), { busy, run, error, errorFor } = useAction(), human = useHuman(), { googleEnabled } = useShop(), [terms, setTerms] = useState(false), [adult, setAdult] = useState(false), ready = terms && adult;
  return (
    <Frame title="Create your account" sub={<>Already have one? <Link className="link" href={`/login?next=${encodeURIComponent(next)}`}>Sign in</Link></>}>
      {q.get("error") === "google_new" && !error && <Notice tone="warn">There is no account for that Google address yet. Tick the two boxes below, then continue with Google again.</Notice>}
      <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const f = new FormData(e.currentTarget); const u = await run(() => api<Me>("POST", "/auth/register", { headers: human.headers(), body: { accept_terms: terms, adult, name: f.get("name"), email: f.get("email"), password: f.get("password"), referral_code: f.get("ref") ?? "", marketing_consent: f.get("news") === "on" } }), { quiet: true }); if (u) enter(u, next); }}>
        <Input label="Your name" name="name" required minLength={2} maxLength={120} autoComplete="name" error={errorFor("name")} />
        <Input label="Email" name="email" type="email" required autoComplete="email" error={errorFor("email")} />
        <Input label="Password" name="password" type="password" required minLength={10} maxLength={128} autoComplete="new-password" hint="At least 10 characters. A short sentence works well." error={errorFor("password")} />
        <Input label="Referral code" name="ref" defaultValue={q.get("ref") ?? ""} maxLength={20} />
        <div className="space-y-1.5 border-t pt-4">
          <Check required checked={terms} onChange={(e) => setTerms(e.target.checked)} label={<>I agree to the <Link href="/terms-and-conditions" target="_blank" className="link">terms</Link>, and I have read the <Link href="/privacy-policy" target="_blank" className="link">privacy policy</Link>.</>} />
          <Check required checked={adult} onChange={(e) => setAdult(e.target.checked)} label="I am 18 or older." />
          <Check name="news" label="Email me offers and new projects. You can stop them at any time." />
        </div>
        {human.widget}
        {error && !error.field && <Notice tone="bad">{error.message}</Notice>}
        <Button type="submit" block size="lg" busy={busy}>Create account</Button>
        {googleEnabled && (ready ? <Google next={next} agreed /> : <p className="text-center text-sm text-muted">Tick the first two boxes to sign up with Google.</p>)}
      </form>
    </Frame>
  );
}

export function Forgot() {
  const { busy, run, error } = useAction(), [sent, setSent] = useState(""), human = useHuman();
  return <Frame title="Reset your password" sub="We email you a link that works for a short time.">{sent ? <Notice tone="ok">If {sent} has an account, a reset link is on its way. Check your spam folder too.</Notice> : <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const email = String(new FormData(e.currentTarget).get("email")); if (await run(() => api("POST", "/auth/forgot-password", { headers: human.headers(), body: { email } }), { quiet: true })) setSent(email); }}><Input label="Email" name="email" type="email" required autoComplete="email" error={error?.message} />{human.widget}<Button type="submit" block size="lg" busy={busy}>Send reset link</Button></form>}<Link href="/login" className="link">Back to sign in</Link></Frame>;
}

export function ResetPassword() {
  const token = useSearchParams().get("token") ?? "", { busy, run, error } = useAction(), [done, setDone] = useState(false);
  if (!token) return <Frame title="This link is incomplete"><Notice tone="warn">Open the link from your email again, or ask for a new one.</Notice><Button asChild><Link href="/forgot-password">Get a new link</Link></Button></Frame>;
  return <Frame title="Choose a new password" sub="This signs you out on every device.">{done ? <><Notice tone="ok">Your password is changed.</Notice><Button asChild block size="lg"><Link href="/login">Sign in</Link></Button></> : <form method="post" className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const password = new FormData(e.currentTarget).get("password"); if (await run(() => api("POST", "/auth/reset-password", { body: { token, password } }), { quiet: true })) setDone(true); }}><Input label="New password" name="password" type="password" required minLength={10} maxLength={128} autoComplete="new-password" hint="At least 10 characters." error={error?.message} /><Button type="submit" block size="lg" busy={busy}>Save password</Button></form>}</Frame>;
}

export function VerifyEmail() {
  const q = useSearchParams(), token = q.get("token") ?? "", change = q.get("change") === "1", { me, setMe } = useShop(), { run } = useAction(), [state, setState] = useState<"busy" | "ok" | string>("busy"), once = useRef(false);
  useEffect(() => { if (once.current) return; once.current = true; api("POST", change ? "/auth/email/confirm" : "/auth/verify-email", { body: { token } }).then(() => { if (change) resetCsrf(); setState("ok"); }).catch((e) => setState(e.message)); }, [token, change]);
  useEffect(() => { if (state === "ok" && me && !me.email_verified) setMe({ ...me, email_verified: true }); }, [state, me, setMe]);
  return <Frame title={state === "ok" ? (change ? "Your new email is in use" : "Your email is confirmed") : "Confirm your email"}>{state === "busy" ? <p className="text-muted">Checking your link…</p> : state === "ok" ? <Button asChild><Link href="/account">Go to my account</Link></Button> : <><Notice tone="warn">{state}</Notice>{me && !me.email_verified && <Button variant="soft" onClick={() => void run(async () => { await api("POST", "/auth/verify-email/resend"); setState("We sent a new link. Please check your email."); })}>Send a new link</Button>}</>}</Frame>;
}

export function Unsubscribe() {
  const q = useSearchParams(), { busy, run, error } = useAction(), [done, setDone] = useState(""), body = { email: q.get("email") ?? "", sig: q.get("sig") ?? "" };
  if (q.get("join")) return <Frame title="Get our emails?" sub={body.email}>{done ? <Notice tone="ok">{done}</Notice> : <><p className="text-muted">New parts and project ideas, now and then.</p><Button busy={busy} onClick={async () => { const r = await run(() => api<{ message: string }>("POST", "/newsletter/confirm", { body }), { quiet: true }); if (r) setDone(r.message); }}>Yes, sign me up</Button></>}{error && <Notice tone="bad">{error.message}</Notice>}</Frame>;
  return <Frame title="Stop marketing emails" sub={q.get("email") ?? undefined}>{done ? <Notice tone="ok">{done}</Notice> : <Button busy={busy} onClick={async () => { const r = await run(() => api<{ message: string }>("GET", `/newsletter/unsubscribe?email=${encodeURIComponent(q.get("email") ?? "")}&sig=${encodeURIComponent(q.get("sig") ?? "")}`), { quiet: true }); if (r) setDone(r.message); }}>Unsubscribe</Button>}{error && <Notice tone="bad">{error.message}</Notice>}<p className="text-sm text-muted">You still get emails about your own orders.</p></Frame>;
}
