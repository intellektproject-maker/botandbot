"use client";
import { ArrowRight, MoveHorizontal } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Picture } from "@/components/shop/bits";
import { buttonStyles } from "@/components/ui/button";
import { cn, inr } from "@/lib/format";
import type { Product } from "@/lib/types";
import SPOTS from "./spots.json";

const FRAMES = 36, src = (i: number) => `/studio/spin/${String(i).padStart(2, "0")}.webp`;
type Point = [x: number, y: number, seen: number];
/** Which marks on the robot belong to which kind of part. The positions were measured on the 3D model, one per frame. */
const MARKS: Record<string, Point[][]> = { uno: [SPOTS.uno], driver: [SPOTS.driver], ultrasonic: [SPOTS.ultrasonic], pack: [SPOTS.cell], holder: [SPOTS.cell], cell: [SPOTS.cell], wheel: [SPOTS["wheel-a"], SPOTS["wheel-b"]] } as unknown as Record<string, Point[][]>;
const spot = (art: string, f: number) => (MARKS[art] ?? []).map((t) => t[f]).find((p) => p[2]);
/** The frame that shows a part closest to you. */
const best = (art: string) => { let at = 0, low = -1; for (let f = 0; f < FRAMES; f++) { const p = spot(art, f); if (p && p[1] > low) { low = p[1]; at = f; } } return at; };

/** Drag, swipe or use the arrow keys to walk around the robot. Point at a part and the robot turns to show it. */
export function RobotExplorer({ kit }: { kit: Product }) {
  const items = (kit.kit?.items ?? []).filter((x, i, all) => MARKS[x.art] && all.findIndex((y) => y.art === x.art) === i);
  const box = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), img = useRef<HTMLImageElement[]>([]), at = useRef(0), drag = useRef<{ x: number; from: number } | null>(null), touched = useRef(false), tween = useRef(0);
  const [ready, setReady] = useState(false), [frame, setFrame] = useState(0), [on, setOn] = useState<string | null>(null);
  const draw = useCallback((v: number) => {
    at.current = ((v % FRAMES) + FRAMES) % FRAMES;
    const i = Math.floor(at.current), c = canvas.current, pic = img.current[i];
    if (c && pic?.complete) { const g = c.getContext("2d")!; g.clearRect(0, 0, c.width, c.height); g.drawImage(pic, 0, 0, c.width, c.height); }
    setFrame(i);
  }, []);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    let raf = 0, live = true, visible = false, last = 0;
    const slow = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const spin = (t: number) => { if (!live) return; if (visible && !touched.current && !slow) { draw(at.current + Math.min(60, t - last) * 0.0042); raf = requestAnimationFrame(spin); } last = t; };
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible && !img.current.length) {
        img.current = Array.from({ length: FRAMES }, (_, i) => { const pic = new Image(); pic.src = src(i); return pic; });
        Promise.all(img.current.map((x) => x.decode().catch(() => {}))).then(() => { if (!live) return; setReady(true); draw(0); last = performance.now(); raf = requestAnimationFrame(spin); });
      } else if (visible) { cancelAnimationFrame(raf); last = performance.now(); raf = requestAnimationFrame(spin); }
    }, { rootMargin: "200px" });
    io.observe(el);
    return () => { live = false; io.disconnect(); cancelAnimationFrame(raf); cancelAnimationFrame(tween.current); };
  }, [draw]);
  const show = (art: string) => {
    setOn(art); touched.current = true;
    if (!ready) return;
    const from = at.current, gap = ((best(art) - from + FRAMES * 1.5) % FRAMES) - FRAMES / 2, time = matchMedia("(prefers-reduced-motion: reduce)").matches ? 1 : 260 + Math.abs(gap) * 34;
    cancelAnimationFrame(tween.current);
    let t0 = 0;
    const step = (t: number) => { t0 ||= t; const k = Math.min(1, (t - t0) / time), e = 1 - (1 - k) ** 3; draw(from + gap * e); if (k < 1) tween.current = requestAnimationFrame(step); };
    tween.current = requestAnimationFrame(step);
  };
  const stop = () => { touched.current = true; cancelAnimationFrame(tween.current); };
  if (items.length < 3) return null; // not this robot's kit
  return (
    <section className="reveal my-4 bg-surface py-10 sm:py-14">
      <div className="wrap grid grid-cols-[minmax(0,1fr)] items-center gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-12">
        <div>
          <h2 className="text-3xl sm:text-4xl">See what goes into a robot</h2>
          <p className="mt-3 max-w-lg text-muted sm:text-lg">Point at a part to find it on the robot.{kit.kit?.items.some((x) => x.alternatives.length) ? " Swap any part when you configure the kit, and the price and stock follow." : ""}</p>
          <ul className="mt-6 max-w-lg divide-y border-y">
            {items.map((x) => (
              <li key={x.art}><Link href={`/products/${x.slug}`} onPointerEnter={(e) => { if (e.pointerType === "mouse") show(x.art); }} onPointerLeave={() => setOn(null)} onFocus={() => show(x.art)} onBlur={() => setOn(null)} className="group flex items-center gap-4 py-2.5">
                <Picture image={x.image} alt="" art={x.art} className={cn("size-13 shrink-0 rounded-md bg-bg transition-shadow", on === x.art && "ring-2 ring-brand")} sizes="52px" />
                <span className="min-w-0 flex-1"><span className="block truncate font-medium transition-colors group-hover:text-link">{x.name}</span><span className="block truncate text-sm text-muted">{x.note}</span></span>
                <b className="num">{inr(x.price)}</b>
              </Link></li>
            ))}
          </ul>
          <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3"><Link href={`/products/${kit.slug}`} className={buttonStyles({ className: "group" })}>{kit.kit?.items.some((x) => x.is_optional || x.alternatives.length) ? "Configure this kit" : "See the kit"}<ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden /></Link><span className="num text-muted">All {kit.kit?.items.filter((x) => !x.is_optional).length} parts for <b className="text-ink">{inr(kit.price)}</b></span></div>
        </div>
        <div className="relative">
          <div ref={box} role="slider" tabIndex={0} aria-label="Two-wheel robot. Turn it around" aria-valuemin={0} aria-valuemax={350} aria-valuenow={frame * 10} aria-valuetext={`${frame * 10} degrees`}
            onKeyDown={(e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); stop(); draw(at.current + (e.key === "ArrowRight" ? 1 : -1)); } }}
            onPointerDown={(e) => { stop(); drag.current = { x: e.clientX, from: at.current }; e.currentTarget.setPointerCapture(e.pointerId); }}
            onPointerMove={(e) => { if (drag.current) draw(drag.current.from + (e.clientX - drag.current.x) / 13); }} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}
            className="soft-edge relative cursor-grab touch-pan-y select-none active:cursor-grabbing">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={src(0)} alt="" width={840} height={600} loading="lazy" draggable={false} className={cn("h-auto w-full", ready && "invisible")} />
            <canvas ref={canvas} width={840} height={600} aria-hidden className={cn("absolute inset-0 size-full", !ready && "hidden")} />
          </div>
          {items.map((x) => {
            const p = spot(x.art, frame), here = on === x.art;
            return (
              <span key={x.art} aria-hidden style={{ left: `${(p ?? [50, 50])[0]}%`, top: `${(p ?? [50, 50])[1]}%` }} className={cn("pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 transition-opacity duration-200", p && ready ? "opacity-100" : "opacity-0", here && "z-10")}>
                <span className={cn("grid place-items-center rounded-full border-2 border-white shadow-lift transition-all duration-200", here ? "size-5 bg-brand" : "size-3.5 bg-ink/70")}>{here && <span className="absolute size-5 rounded-full bg-brand/45 motion-safe:animate-ping" />}</span>
                {here && <span className="absolute bottom-full left-1/2 mb-2 -translate-x-1/2 animate-fade whitespace-nowrap rounded-md bg-ink px-3 py-1.5 text-sm font-semibold text-bg">{x.name}</span>}
              </span>
            );
          })}
          <span className="pointer-events-none absolute bottom-0 left-1/2 inline-flex -translate-x-1/2 items-center gap-2 rounded-md bg-bg/85 px-3 py-1.5 text-sm font-medium text-muted"><MoveHorizontal className="size-4" aria-hidden />Drag to turn</span>
        </div>
      </div>
    </section>
  );
}
