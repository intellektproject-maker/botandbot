"use client";
import { Check, Copy, ExternalLink, ImageUp, LoaderCircle, RotateCcw } from "lucide-react";
import Image from "next/image";
import { useId, useRef, useState } from "react";
import { toast } from "sonner";
import { Load } from "@/components/account/load";
import { useLoad } from "@/components/account/use-load";
import { Badge } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { api, message } from "@/lib/api";
import { cn, plural } from "@/lib/format";
import { useCan } from "./shell";
import { isFilm, Page, Panel, uploadMedia } from "./ui";

type Slot = { kind: "picture" | "film"; key: string; name: string; file: string; width: number; height: number; prompt: string; url: string; own: boolean; can_edit: boolean };
type Slots = { look: string; clean_up: string; groups: { name: string; note: string; slots: Slot[] }[] };
type Result = { file: string; ok: boolean; text: string };

export function CopyButton({ text, label = "Copy prompt", className }: { text: string; label?: string; className?: string }) {
  const [done, setDone] = useState(false);
  return <Button size="sm" variant="outline" className={className} onClick={() => navigator.clipboard.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1600); }).catch(() => toast.error("Your browser did not allow copying. Select the text instead."))}>{done ? <Check className="size-4 text-ok" aria-hidden /> : <Copy className="size-4" aria-hidden />}{done ? "Copied" : label}</Button>;
}

export function Pictures() {
  const q = useLoad<Slots>("/admin/pictures"), can = useCan(), [results, setResults] = useState<Result[]>([]), [busy, setBusy] = useState(""), [over, setOver] = useState(false), input = useRef<HTMLInputElement>(null), id = useId();
  const swap = (s: Slot) => q.setData({ ...q.data!, groups: q.data!.groups.map((g) => ({ ...g, slots: g.slots.map((x) => (x.key === s.key ? s : x)) })) });
  const drop = async (files: File[]) => {
    if (!q.data || !files.length) return;
    let groups = q.data.groups; const out: Result[] = [];
    files = files.toSorted((a, b) => Number(isFilm(a)) - Number(isFilm(b))); // a new picture clears the old film, so films go last
    for (const [n, f] of files.entries()) {
      setBusy(`Uploading ${n + 1} of ${files.length}`);
      const stem = f.name.replace(/\.[^.]+$/, "").trim(), slot = groups.flatMap((g) => g.slots).find((s) => s.key === stem.toLowerCase().replace(/\s+/g, "-"));
      try {
        const url = await uploadMedia(f);
        if (slot) { const s = await api<Slot>("PUT", `/admin/pictures/${slot.key}`, { body: { url } }); groups = groups.map((g) => ({ ...g, slots: g.slots.map((x) => (x.key === s.key ? s : x)) })); out.push({ file: f.name, ok: true, text: slot.name }); }
        else { const p = await api<{ name: string; position: number }>("POST", "/admin/pictures/products", { body: { name: stem, url } }); out.push({ file: f.name, ok: true, text: `${p.name}, photo ${p.position}` }); }
      } catch (e) { out.push({ file: f.name, ok: false, text: message(e) }); }
      setResults([...out]);
    }
    q.setData({ ...q.data, groups }); setBusy("");
    const good = out.filter((x) => x.ok).length;
    if (good) toast.success(`${plural(good, "picture")} placed. The store shows ${good === 1 ? "it" : "them"} within a minute.`);
  };
  return (
    <Page title="Pictures" sub="Every picture in the store, with its size, file name and a prompt for an image generator. Replace any of them by uploading a new one.">
      <Load q={q}>{(d) => { const all = d.groups.flatMap((g) => g.slots), own = all.filter((s) => s.own).length; return (
        <div className="space-y-4">
          <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); void drop([...e.dataTransfer.files]); }} className={cn("panel flex flex-col items-center border-2 border-dashed px-4 py-9 text-center transition-colors", over && "border-brand bg-tile")}>
            {busy ? <LoaderCircle className="size-8 animate-spin text-link" aria-hidden /> : <ImageUp className="size-8 text-link" strokeWidth={1.6} aria-hidden />}
            <p className="mt-3 text-lg font-semibold" role="status">{busy || "Drop all your pictures here at once"}</p>
            <p className="mt-1 max-w-xl text-muted">File names decide where each one goes. <code className="font-mono text-sm">cat-sensors.jpg</code> becomes the Sensors category picture, and <code className="font-mono text-sm">BB-SEN-001-1.jpg</code> becomes the first photo of the product with that SKU.</p>
            <label htmlFor={id} className="sr-only">Choose pictures</label><input ref={input} id={id} type="file" multiple accept="image/jpeg,image/png,image/webp,image/avif,video/mp4" className="sr-only" tabIndex={-1} onChange={(e) => { void drop([...(e.target.files ?? [])]); e.target.value = ""; }} />
            <Button className="mt-4" busy={!!busy} onClick={() => input.current?.click()}>Choose files</Button>
          </div>
          {results.length > 0 && <Panel title="Last upload"><ul className="divide-y">{results.map((r) => <li key={r.file} className="flex flex-wrap items-center gap-3 py-2"><Badge tone={r.ok ? "ok" : "bad"}>{r.ok ? "Placed" : "Not placed"}</Badge><span className="font-mono text-sm">{r.file}</span><span className="text-muted">{r.text}</span></li>)}</ul></Panel>}
          <Panel title="Prompts that keep one look" action={<span className="num text-sm text-muted">{own} of {all.length} replaced</span>}><div className="grid grid-cols-1 gap-4 lg:grid-cols-2"><div><p className="mb-2">Add this line when a new picture looks different from the others.</p><CopyButton text={d.look} label="Copy the look line" /></div><div><p className="mb-2">For product photos, use your real photo and clean only the background. An invented picture can show the wrong pins or connector.</p><CopyButton text={d.clean_up} label="Copy the clean-up prompt" /></div></div></Panel>
          {d.groups.map((g) => <section key={g.name}><h2 className="mt-8 text-xl">{g.name}</h2><p className="mb-4 mt-1 text-muted">{g.note}</p><ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">{g.slots.map((s) => <SlotCard key={s.key} s={s} set={swap} />)}</ul></section>)}
          {can("products.manage") && <p className="pt-4 text-muted">Product photos can also be added one by one on each product page.</p>}
        </div>); }}</Load>
    </Page>
  );
}

function SlotCard({ s, set }: { s: Slot; set: (s: Slot) => void }) {
  const id = useId(), [busy, setBusy] = useState(false), [open, setOpen] = useState(false), [over, setOver] = useState(false), tall = s.height > s.width, film = s.kind === "film";
  const put = async (f?: File | null) => { if (!f || !s.can_edit) return; setBusy(true); try { set(await api<Slot>("PUT", `/admin/pictures/${s.key}`, { body: { url: await uploadMedia(f) } })); toast.success(`${s.name} updated`); } catch (e) { toast.error(message(e)); } setBusy(false); };
  return (
    <li className="panel flex flex-col overflow-hidden" onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); e.stopPropagation(); setOver(false); void put(e.dataTransfer.files[0]); }}>
      <div className={cn("relative aspect-[16/9] bg-tile", over && "ring-2 ring-inset ring-brand")}>{s.url && film ? <video src={s.url} muted loop playsInline controls preload="metadata" className="absolute inset-0 size-full object-cover" /> : s.url ? <Image src={s.url} alt="" fill sizes="(max-width: 640px) 100vw, 420px" className={tall || s.key.startsWith(("brand")) || /^(logo|favicon|robot)/.test(s.key) ? "object-contain p-2" : "object-cover"} /> : <span className="absolute inset-0 grid place-items-center text-muted">{film ? "No film yet" : "No picture yet"}</span>}
        <span className="absolute left-2.5 top-2.5"><Badge tone={s.own ? "ok" : "neutral"}>{s.own ? (film ? "Your film" : "Your picture") : s.url ? "Default picture" : "Optional"}</Badge></span>{busy && <span className="absolute inset-0 grid place-items-center bg-bg/75"><LoaderCircle className="size-6 animate-spin" aria-label="Uploading" /></span>}</div>
      <div className="flex flex-1 flex-col p-4"><h3 className="text-[length:var(--body)] leading-snug">{s.name}</h3><p className="mt-1 text-sm text-muted"><code className="font-mono text-[13px] text-ink">{s.file}</code>, <span className="num">{s.width} × {s.height}</span></p>
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className={cn("mt-2 text-left text-sm text-muted", !open && "line-clamp-2")}>{s.prompt}</button>
        <div className="mt-auto flex flex-wrap gap-2 pt-4">{s.can_edit && <><label htmlFor={id} className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md bg-brand px-3 text-sm font-semibold text-white focus-within:outline focus-within:outline-3 focus-within:outline-offset-2 focus-within:outline-link"><ImageUp className="size-4" aria-hidden />{s.own ? "Replace" : "Upload"}<span className="sr-only"> {s.name}</span><input id={id} type="file" accept={film ? "video/mp4" : "image/jpeg,image/png,image/webp,image/avif"} className="sr-only" onChange={(e) => { void put(e.target.files?.[0]); e.target.value = ""; }} /></label></>}<CopyButton text={s.prompt} />
          {s.own && <Button size="icon-sm" variant="ghost" aria-label={`Open ${s.name}`} asChild><a href={s.url} target="_blank" rel="noreferrer"><ExternalLink className="size-4" /></a></Button>}{s.own && s.can_edit && <Button size="icon-sm" variant="ghost" aria-label={`Remove ${s.name}`} title="Remove" onClick={async () => { try { set(await api<Slot>("PUT", `/admin/pictures/${s.key}`, { body: { url: "" } })); } catch (e) { toast.error(message(e)); } }}><RotateCcw className="size-4" /></Button>}</div></div>
    </li>
  );
}
