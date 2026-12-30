"use client";
import { BadgeCheck, Copy, ImagePlus, Sparkles, Star, X } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, day, inr } from "@/lib/format";
import type { Page, Product } from "@/lib/types";
import { Picture } from "./bits";
import { useAction, useShop } from "./provider";

export function CodeBlock({ code }: { code: string }) {
  return <div className="relative"><pre className="code max-h-[460px]" tabIndex={0}><code>{code}</code></pre><button type="button" onClick={() => navigator.clipboard.writeText(code).then(() => toast.success("Code copied"), () => toast.error("Your browser blocked copying"))} className="absolute right-3 top-3 inline-flex h-9 items-center gap-2 rounded-md bg-white/12 px-3 text-sm font-semibold text-white hover:bg-white/22"><Copy className="size-4" aria-hidden />Copy</button></div>;
}

export function Explain({ p }: { p: Product }) {
  const { busy, run, error } = useAction(), [text, setText] = useState("");
  return (
    <div className="rounded-lg bg-tile p-5">
      <div className="flex flex-wrap items-center justify-between gap-3"><p className="font-semibold">New to this part?</p><Button size="sm" busy={busy} onClick={async () => { const r = await run(() => api<{ text: string }>("POST", `/products/${p.slug}/explain`), { quiet: true }); if (r) setText(r.text); }}><Sparkles className="size-4" aria-hidden />Explain it simply</Button></div>
      <div aria-live="polite">{error && <p className="mt-3 text-bad">{error.message}</p>}{text && <><p className="mt-4 whitespace-pre-line">{text}</p><p className="mt-3 text-sm text-muted">Written by AI from this product&apos;s data. Check the datasheet for ratings.</p></>}</div>
    </div>
  );
}

export function Bundle({ p }: { p: Product }) {
  const { addMany } = useShop(), all = [p, ...p.bought_together.filter((x) => x.in_stock && x.variant_count === 1 && x.kind === "simple")], [on, setOn] = useState<number[]>(all.map((x) => x.id)), [busy, setBusy] = useState(false);
  if (all.length < 2 || !p.in_stock || p.kind === "kit") return null;
  const picked = all.filter((x) => on.includes(x.id)), total = picked.reduce((a, x) => a + Number(x.price) * x.min_qty, 0);
  return (
    <section className="wrap py-10"><h2 className="mb-5 text-2xl">Works well with</h2>
      <div className="flex flex-col gap-6 rounded-lg bg-tile p-5 sm:p-7 lg:flex-row lg:items-center">
        <ul className="grid flex-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">{all.map((x) => <li key={x.id}><label className="flex cursor-pointer items-center gap-3"><input type="checkbox" checked={on.includes(x.id)} disabled={x.id === p.id} onChange={() => setOn((o) => (o.includes(x.id) ? o.filter((y) => y !== x.id) : [...o, x.id]))} className="size-5 shrink-0 accent-[var(--brand)]" /><Picture image={x.image} alt="" art={x.art} className="size-14 shrink-0 bg-bg" sizes="56px" /><span className="min-w-0"><span className="line-clamp-2 text-sm font-semibold">{x.name}</span><span className="num text-sm text-muted">{inr(x.price)}</span></span></label></li>)}</ul>
        <div className="shrink-0 lg:text-right"><p className="num text-2xl font-bold">{inr(total)}</p><Button className="mt-2" busy={busy} disabled={!picked.length} onClick={async () => { setBusy(true); await addMany(picked.map((x) => ({ variant_id: x.variant_id, qty: x.min_qty }))); setBusy(false); }}>Add {picked.length} to cart</Button></div>
      </div>
    </section>
  );
}

type Review = { id: number; rating: number; title: string; body: string; images: string[]; verified: boolean; author: string; date: string };
type Qa = { id: number; question: string; answer: string; author: string; date: string };

function SignInFirst({ what, slug }: { what: string; slug: string }) { return <Notice><Link href={`/login?next=/products/${slug}`} className="link">Sign in</Link> to {what}.</Notice>; }

export function Reviews({ p }: { p: Product }) {
  const { me } = useShop(), { busy, run } = useAction(), [page, setPage] = useState<Page<Review> | null>(null), [n, setN] = useState(1), [open, setOpen] = useState(false), [rating, setRating] = useState(0), [images, setImages] = useState<string[]>([]), [sent, setSent] = useState("");
  useEffect(() => { let live = true; api<Page<Review>>("GET", `/products/${p.slug}/reviews?page=${n}`).then((r) => { if (live) setPage((old) => (n > 1 && old ? { ...r, items: [...old.items, ...r.items] } : r)); }).catch(() => {}); return () => { live = false; }; }, [p.slug, n]);
  const total = Object.values(p.rating_spread).reduce((a, b) => a + b, 0);
  const upload = async (files: FileList | null) => { for (const f of [...(files ?? [])].slice(0, 4 - images.length)) { const form = new FormData(); form.append("file", f); const r = await run(() => api<{ url: string }>("POST", "/uploads/review-image", { form })); if (r) setImages((x) => [...x, r.url]); } };
  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-6">
        {total > 0 ? (
          <div className="flex items-center gap-8"><p className="num text-5xl font-bold tracking-tight">{Number(p.rating).toFixed(1)}</p><ul className="w-52 space-y-1">{Object.entries(p.rating_spread).sort((a, b) => +b[0] - +a[0]).map(([s, c]) => <li key={s} className="flex items-center gap-2 text-sm"><span className="num w-3">{s}</span><span className="track flex-1"><i style={{ width: `${(c / total) * 100}%`, background: "var(--star)" }} /></span><span className="num w-6 text-right text-muted">{c}</span></li>)}</ul></div>
        ) : <p className="text-muted">No reviews yet. If you have used this part, tell others how it went.</p>}
        <Button variant="outline" onClick={() => setOpen((v) => !v)} aria-expanded={open}>Write a review</Button>
      </div>
      {open && (sent ? <Notice tone="ok" className="mt-5">{sent}</Notice> : !me ? <div className="mt-5"><SignInFirst what="write a review" slug={p.slug} /></div> : (
        <form method="post" className="mt-6 max-w-xl space-y-4 rounded-lg bg-surface p-5" onSubmit={async (e) => { e.preventDefault(); if (!rating) { toast.error("Choose a star rating first."); return; } const f = new FormData(e.currentTarget); const r = await run(() => api<{ message: string }>("POST", `/products/${p.slug}/reviews`, { body: { rating, title: f.get("title"), body: f.get("body"), images } })); if (r) setSent(r.message); }}>
          <fieldset><legend className="mb-1.5 text-sm font-semibold">Your rating</legend><div className="flex">{[1, 2, 3, 4, 5].map((s) => <label key={s} className="cursor-pointer p-1"><input type="radio" name="rating" value={s} className="peer sr-only" onChange={() => setRating(s)} /><Star className={cn("size-8 rounded-sm transition active:scale-90 peer-focus-visible:outline-3 peer-focus-visible:outline-link", s <= rating ? "fill-star text-star" : "text-muted")} aria-hidden /><span className="sr-only">{s} {s === 1 ? "star" : "stars"}</span></label>)}</div></fieldset>
          <Input label="Title" name="title" maxLength={120} /><Textarea label="What should others know?" name="body" maxLength={4000} />
          <div className="flex flex-wrap items-center gap-3">{images.map((u) => <span key={u} className="relative"><Image src={u} alt="Your photo" width={72} height={72} unoptimized className="size-18 rounded-md object-cover" /><button type="button" aria-label="Remove photo" onClick={() => setImages((x) => x.filter((y) => y !== u))} className="absolute -right-2 -top-2 grid size-7 place-items-center rounded-full border bg-bg"><X className="size-4" /></button></span>)}{images.length < 4 && <label className="grid size-18 cursor-pointer place-items-center rounded-md border border-dashed text-muted hover:border-ink"><ImagePlus className="size-6" aria-hidden /><span className="sr-only">Add photos</span><input type="file" accept="image/jpeg,image/png,image/webp" multiple className="sr-only" onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} /></label>}</div>
          <Button type="submit" busy={busy}>Send review</Button><p className="text-sm text-muted">Our team checks each review and photo before it appears.</p>
        </form>
      ))}
      {!page ? <Skeleton className="mt-6 h-24" /> : <ul className="mt-6 divide-y">{page.items.map((r) => <li key={r.id} className="py-5"><p className="flex flex-wrap items-center gap-2"><span className="flex" role="img" aria-label={`${r.rating} out of 5 stars`}>{[1, 2, 3, 4, 5].map((s) => <Star key={s} className={cn("size-4", s <= r.rating ? "fill-star text-star" : "text-line")} />)}</span><b>{r.title}</b></p><p className="mt-1 whitespace-pre-line">{r.body}</p>{r.images.length > 0 && <div className="mt-3 flex gap-2">{r.images.map((u) => <a key={u} href={u} target="_blank" rel="noreferrer"><Image src={u} alt="Photo from the reviewer" width={88} height={88} className="size-22 rounded-md object-cover" /></a>)}</div>}<p className="mt-2 flex items-center gap-2 text-sm text-muted">{r.author}, {day(r.date)}{r.verified && <span className="inline-flex items-center gap-1 text-ok"><BadgeCheck className="size-4" aria-hidden />Bought here</span>}</p></li>)}</ul>}
      {page && page.page < page.pages && <Button variant="soft" onClick={() => setN(n + 1)}>Show more reviews</Button>}
    </div>
  );
}

export function Questions({ p }: { p: Product }) {
  const { me } = useShop(), { busy, run, errorFor } = useAction(), [page, setPage] = useState<Page<Qa> | null>(null), [sent, setSent] = useState("");
  useEffect(() => { api<Page<Qa>>("GET", `/products/${p.slug}/questions`).then(setPage).catch(() => {}); }, [p.slug]);
  return (
    <div className="space-y-6">
      {page && page.items.length > 0 ? <ul className="divide-y">{page.items.map((q) => <li key={q.id} className="py-4"><p className="font-semibold">{q.question}</p><p className="mt-1 whitespace-pre-line">{q.answer}</p><p className="mt-1 text-sm text-muted">Asked by {q.author}, {day(q.date)}</p></li>)}</ul> : <p className="text-muted">No questions yet. Ask us anything about wiring, ratings or fit.</p>}
      {sent ? <Notice tone="ok">{sent}</Notice> : !me ? <SignInFirst what="ask a question" slug={p.slug} /> : <form method="post" className="flex max-w-xl flex-col gap-3" onSubmit={async (e) => { e.preventDefault(); const question = String(new FormData(e.currentTarget).get("question")); const r = await run(() => api<{ message: string }>("POST", `/products/${p.slug}/questions`, { body: { question } }), { quiet: true }); if (r) setSent(r.message); }}><Textarea label="Your question" name="question" required minLength={8} maxLength={500} error={errorFor("question")} rows={3} /><Button type="submit" className="self-start" busy={busy}>Ask</Button></form>}
    </div>
  );
}
