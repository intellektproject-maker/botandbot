"use client";
import { ArrowRight, ChevronLeft, ChevronRight, Pause, Play } from "lucide-react";
import Image, { getImageProps } from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { buttonStyles } from "@/components/ui/button";
import { cn } from "@/lib/format";
import type { Banner } from "@/lib/types";

const EVERY = 7000;
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The film behind a banner loads after the page settles, on wide screens only, and never with data saving or reduced motion. */
function Film({ src, on }: { src: string; on: boolean }) {
  const ref = useRef<HTMLVideoElement>(null), [want, setWant] = useState(false), [seen, setSeen] = useState(false);
  useEffect(() => {
    const save = (navigator as { connection?: { saveData?: boolean } }).connection?.saveData;
    if (calm() || save || innerWidth < 768) return;
    const id = setTimeout(() => setWant(true), 900);
    return () => clearTimeout(id);
  }, []);
  useEffect(() => { const v = ref.current; if (!v) return; if (on) v.play().catch(() => {}); else v.pause(); }, [on, want]);
  return want ? <video ref={ref} src={src} muted loop playsInline autoPlay preload="auto" aria-hidden tabIndex={-1} onPlaying={() => setSeen(true)} className={cn("absolute inset-0 size-full object-cover object-right transition-opacity duration-700", !seen && "opacity-0")} /> : null;
}

/** One download for each screen: the tall picture on phones, the wide one everywhere else. */
function Photo({ b, first }: { b: Banner; first: boolean }) {
  const wide = b.image_url ?? b.mobile_image_url, tall = b.mobile_image_url ?? wide;
  if (!wide || !tall) return null;
  const { props: w } = getImageProps({ src: wide, alt: "", fill: true, sizes: "(min-width:1400px) 1368px, 100vw", quality: 82 }), { props: t } = getImageProps({ src: tall, alt: "", fill: true, sizes: "100vw", ...(first ? { loading: "eager", fetchPriority: "high" } as const : {}) });
  return <picture><source media="(min-width:640px)" srcSet={w.srcSet} sizes={w.sizes} /><img {...t} alt="" className={cn("object-cover sm:object-right", b.mobile_image_url ? "object-bottom" : "object-right")} /></picture>;
}

function Slide({ b, on, first, warm, playing }: { b: Banner; on: boolean; first: boolean; warm: boolean; playing: boolean }) {
  const dark = b.theme === "dark";
  return (
    <div role="group" aria-roledescription="slide" aria-label={b.title} aria-hidden={!on} inert={!on} className={cn("absolute inset-0 transition-opacity duration-700", on ? "z-10 opacity-100" : "opacity-0", dark ? "bg-navy text-white" : "bg-[#e3e7ec] text-[#0b1220]")}>
      <div className={cn("absolute inset-0 sm:left-[24%] lg:left-0", on && "motion-safe:animate-drift")}>
        {(first || warm) && <Photo b={b} first={first} />}
        {b.video_url && <Film src={b.video_url} on={on && playing} />}
      </div>
      {/* Keeps the words readable on busy pictures, on the side where they sit. */}
      <span aria-hidden className={cn("absolute inset-0 max-sm:bg-linear-to-b sm:bg-linear-to-r", dark ? "from-[#050b18]/85 to-transparent to-45% sm:max-lg:from-[#050b18] sm:max-lg:from-24% sm:max-lg:to-60%" : "from-white/90 via-white/55 via-30% to-transparent to-55% sm:max-lg:from-[#e3e7ec] sm:max-lg:from-24% sm:max-lg:to-60%")} />
      <div className="relative flex h-full max-w-[640px] flex-col p-6 pt-7 sm:justify-center sm:p-10 lg:px-14">
        <div key={String(on)} className={cn("max-w-[19rem] sm:max-w-[17rem] md:max-w-[19rem] lg:max-w-[25rem] xl:max-w-[29rem]", on && "[&>*]:animate-rise [&>*:nth-child(2)]:[animation-delay:.09s] [&>*:nth-child(3)]:[animation-delay:.18s]")}>
          <h2 className="text-[clamp(1.85rem,1.1rem+2.9vw,3.3rem)] font-bold leading-[1.04] tracking-[-.022em]">{b.title}</h2>
          {b.subtitle && <p className={cn("mt-3 line-clamp-2 text-pretty text-[length:var(--body)] leading-relaxed sm:mt-4 sm:line-clamp-none sm:text-[1.0625rem]", dark ? "text-white/85" : "text-[#2f3a4a]")}>{b.subtitle}</p>}
          {b.link_url && <Link href={b.link_url} className={buttonStyles({ variant: dark ? "primary" : "ink", className: "group mt-4 sm:mt-7 sm:h-12 sm:px-6" })}>{b.link_label || "See more"}<ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden /></Link>}
        </div>
      </div>
    </div>
  );
}

function Promo({ b }: { b: Banner }) {
  const dark = b.theme === "dark";
  return (
    <Link href={b.link_url || "/offers"} className={cn("card group relative block h-[10.5rem] overflow-hidden rounded-lg sm:h-[13rem] lg:h-[13rem]", dark ? "bg-navy text-white" : "bg-[#e3e7ec] text-[#0b1220]")}>
      {b.image_url && <Image src={b.image_url} alt="" fill sizes="(min-width:1024px) 680px, 100vw" className="shot object-cover object-[100%_55%]" />}
      <span className="relative flex h-full max-w-[42%] flex-col p-5 sm:max-w-[40%] sm:p-7"><span className="display text-xl leading-tight sm:text-[1.625rem]">{b.title}</span>{b.subtitle && <span className={cn("mt-1.5 hidden text-[length:var(--body)] sm:block", dark ? "text-white/80" : "text-[#3d4757]")}>{b.subtitle}</span>}<span className="mt-auto inline-flex items-center gap-1.5 whitespace-nowrap pt-4 text-sm font-semibold sm:text-[length:var(--body)]">{b.link_label || "See more"}<ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden /></span></span>
    </Link>
  );
}

/** Banners come from the admin. The slider stops when you point at it, focus it, press pause, or prefer less motion. */
export function Hero({ banners }: { banners: Banner[] }) {
  const slides = banners.filter((b) => b.placement === "hero"), promos = banners.filter((b) => b.placement === "promo").slice(0, 2), n = slides.length;
  const [at, setAt] = useState(0), [warm, setWarm] = useState(false), [auto, setAuto] = useState(true), [hold, setHold] = useState(false), start = useRef<number | null>(null);
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (calm()) setAuto(false); }, []);
  useEffect(() => { const id = setTimeout(() => setWarm(true), 2500); return () => clearTimeout(id); }, []); // the other pictures wait until the first one is up
  const go = (d: number) => setAt((i) => (i + d + n) % n), run = auto && !hold && n > 1;
  useEffect(() => { if (!run) return; const id = setTimeout(() => setAt((i) => (i + 1) % n), EVERY); return () => clearTimeout(id); }, [run, at, n]);
  if (!n) return null;
  const dark = slides[at].theme === "dark", ctl = cn("grid size-9 place-items-center rounded-md border backdrop-blur transition", dark ? "border-white/25 bg-white/10 text-white hover:bg-white/20" : "border-black/12 bg-white/70 text-[#0b1220] hover:bg-white");
  return (
    <section aria-label="Featured" className="wrap space-y-3 pt-3 sm:space-y-4 sm:pt-4">
      <div aria-roledescription="carousel" className="relative h-[520px] overflow-hidden rounded-lg bg-tile sm:h-[430px] lg:h-[clamp(300px,min(34vw,56svh),540px)]"
        onPointerEnter={(e) => e.pointerType === "mouse" && setHold(true)} onPointerLeave={() => setHold(false)} onFocus={() => setHold(true)} onBlur={() => setHold(false)}
        onPointerDown={(e) => { start.current = e.pointerType === "mouse" ? null : e.clientX; }} onPointerUp={(e) => { if (start.current !== null) { const d = e.clientX - start.current; if (Math.abs(d) > 44) go(d < 0 ? 1 : -1); } start.current = null; }} style={{ touchAction: "pan-y" }}>
        {slides.map((b, i) => <Slide key={i} b={b} on={i === at} first={i === 0} warm={warm || i === at} playing={auto} />)}
        {n > 1 && (
          <div className="absolute inset-x-4 bottom-4 z-20 flex items-center gap-2 sm:inset-x-10 sm:bottom-6 lg:inset-x-14">
            <div className="flex flex-1 gap-1.5 sm:max-w-44">{slides.map((b, i) => <button key={i} type="button" onClick={() => setAt(i)} aria-label={`Show ${b.title}`} aria-current={i === at} className="group/dot flex h-9 flex-1 items-center"><span className={cn("relative h-[3px] w-full overflow-hidden rounded-full transition-[height] group-hover/dot:h-[5px]", dark ? "bg-white/25" : "bg-black/15")}>{i === at && <span key={`${at}${run}`} className={cn("absolute inset-0 origin-left", dark ? "bg-white" : "bg-[#0b1220]")} style={run ? { animation: `fill ${EVERY}ms linear` } : undefined} />}</span></button>)}</div>
            <span className="ml-auto flex gap-1.5"><button type="button" onClick={() => setAuto((v) => !v)} aria-label={auto ? "Pause the banners" : "Play the banners"} className={ctl}>{auto ? <Pause className="size-4" /> : <Play className="size-4" />}</button><button type="button" onClick={() => go(-1)} aria-label="Previous banner" className={cn(ctl, "hidden sm:grid")}><ChevronLeft className="size-4.5" /></button><button type="button" onClick={() => go(1)} aria-label="Next banner" className={cn(ctl, "hidden sm:grid")}><ChevronRight className="size-4.5" /></button></span>
          </div>
        )}
      </div>
      {promos.length > 0 && <div className="grid gap-3 sm:grid-cols-2 sm:gap-4">{promos.map((b) => <Promo key={b.title} b={b} />)}</div>}
    </section>
  );
}
