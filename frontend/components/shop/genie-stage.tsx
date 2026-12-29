"use client";
import { Sparkles, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Assistant } from "@/components/projects/assistant";
import { Button } from "@/components/ui/button";
import { Overlay } from "@/components/ui/overlay";
import { cn } from "@/lib/format";
import { drawer, type Drawer } from "./genie-gl";

export const PICTURE = "/studio/genie/genie.webp", FACE = "/studio/genie/face.webp";
const OUT = 2.3, IN = 0.85, TALK_FROM = 2.8, PER_LETTER = 0.05; // seconds
type Dot = { x: number; y: number; vx: number; vy: number; born: number; life: number; size: number; kind: "puff" | "star"; hue: number };
const clamp = (v: number) => Math.min(1, Math.max(0, v)), soft = (v: number) => v * v * (3 - 2 * v);

function star(c: CanvasRenderingContext2D, x: number, y: number, r: number, turn: number) {
  c.beginPath();
  for (let i = 0; i < 8; i++) { const a = turn + (i * Math.PI) / 4, k = i % 2 ? r * 0.2 : r; c.lineTo(x + Math.cos(a) * k, y + Math.sin(a) * k); }
  c.closePath(); c.fill();
}
function puffPicture() {
  const s = document.createElement("canvas"); s.width = s.height = 64;
  const c = s.getContext("2d")!, g = c.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, "rgba(120,220,255,.34)"); g.addColorStop(0.45, "rgba(70,165,255,.13)"); g.addColorStop(1, "rgba(40,90,255,0)");
  c.fillStyle = g; c.fillRect(0, 0, 64, 64); return s;
}

/** The genie, his words and the assistant panel. `gone` is called when he has poured back into the portal. */
export default function GenieStage({ says, lift, gone }: { says: string; lift: string; gone: () => void }) {
  const canvas = useRef<HTMLCanvasElement>(null), clock = useRef({ start: 0, leave: 0 }), over = useRef(false), done = useRef(gone);
  const [still, setStill] = useState(false), [letters, setLetters] = useState(-1), [leaving, setLeaving] = useState(false), [chat, setChat] = useState(false), [left, setLeft] = useState(false);
  useEffect(() => { done.current = gone; }, [gone]);
  const leave = useCallback(() => { if (clock.current.leave) return; clock.current.leave = performance.now(); setLeaving(true); }, []);
  const open = () => { setChat(true); leave(); };

  // Without the graphics card, or when the visitor asked for less motion, he stands still and only fades in.
  useEffect(() => {
    const box = canvas.current!, quiet = matchMedia("(prefers-reduced-motion: reduce)").matches, c = box.getContext("2d"), scale = Math.min(2, devicePixelRatio || 1), image = new Image();
    let art: Drawer | null = null, raf = 0, alive = true, dots: Dot[] = [], last = 0, owed = 0, skip = false, burst = false, shown = -1, blinkAt = 3.4, lean: [number, number] = [0, 0], want: [number, number] = [0, 0];
    const puff = puffPicture(), size: [number, number] = [box.clientWidth, box.clientHeight], fig = [size[0] - 72, ((size[0] - 72) * 4) / 3], mouth: [number, number] = [size[0] * 0.62, size[1] - 12];
    const look = (e: PointerEvent) => { const r = box.getBoundingClientRect(); want = [Math.max(-1, Math.min(1, (e.clientX - r.left - r.width / 2) / 500)), Math.max(-1, Math.min(1, (e.clientY - r.top - r.height / 4) / 400))]; };
    const add = (n: number, make: () => Omit<Dot, "born">, now: number) => { for (let i = 0; i < n; i++) dots.push({ ...make(), born: now }); };
    const R = (a: number, b: number) => a + Math.random() * (b - a);

    const frame = (ms: number) => {
      if (!alive || !c || !art) return;
      raf = requestAnimationFrame(frame);
      const s = (ms - clock.current.start) / 1000, out = clock.current.leave ? (ms - clock.current.leave) / 1000 : 0;
      if (s > 7 && !out && (skip = !skip)) return; // half the frames are enough once he only floats
      const dt = Math.min(0.05, s - last); last = s;
      const come = clamp((s - 0.35) / OUT), p = out ? 1 - soft(clamp(out / IN)) : 0.35 * come + 0.65 * soft(come), portal = clamp(s / 0.4) * (out ? 1 - clamp((out - IN + 0.1) / 0.25) : 1 - 0.65 * clamp((s - OUT - 0.5) / 0.8));
      const words = Math.floor((s - TALK_FROM) / PER_LETTER), talking = !out && s > TALK_FROM && words < says.length;
      if (!out && words !== shown && words >= 0 && words <= says.length) { shown = words; setLetters(words); }
      lean = [lean[0] + (want[0] - lean[0]) * Math.min(1, dt * 5), lean[1] + (want[1] - lean[1]) * Math.min(1, dt * 5)];
      const hello = (s - OUT) % 8.5, wave = s > OUT && hello < 2.2 ? Math.sin((hello / 2.2) * Math.PI) * (-0.1 + Math.sin(hello * 9.5) * 0.17) : Math.sin(s * 1.3) * 0.018;
      if (s > blinkAt + 0.2) blinkAt = s + R(2.2, 4.6);
      const blink = s > blinkAt ? Math.sin(clamp((s - blinkAt) / 0.2) * Math.PI) : 0;

      c.setTransform(scale, 0, 0, scale, 0, 0); c.clearRect(0, 0, ...size);
      // the portal
      if (portal > 0) {
        const w = 58 * portal * (1 + 0.05 * Math.sin(s * 9)), glow = c.createRadialGradient(0, 0, 2, 0, 0, w);
        glow.addColorStop(0, `rgba(190,245,255,${0.95 * portal})`); glow.addColorStop(0.35, `rgba(56,190,255,${0.7 * portal})`); glow.addColorStop(1, "rgba(30,90,255,0)");
        c.save(); c.translate(...mouth); c.scale(1, 0.2); c.fillStyle = glow; c.beginPath(); c.arc(0, 0, w, 0, 7); c.fill();
        c.lineWidth = 3; for (let i = 0; i < 2; i++) { c.strokeStyle = `rgba(70,205,255,${0.75 * portal})`; c.beginPath(); c.arc(0, 0, w * (0.62 + i * 0.25), s * (4 - i * 7), s * (4 - i * 7) + 4.2); c.stroke(); }
        c.restore();
      }
      // smoke and sparks
      const moving = (s > 0.3 && come < 1) || (out > 0 && out < IN);
      if (moving) {
        owed += dt * 46; const n = Math.floor(owed); owed -= n; // the same smoke on slow and fast screens
        add(n, () => ({ x: mouth[0] + R(-16, 16), y: mouth[1] - 4, vx: R(-70, 70), vy: R(-430, -110), life: R(0.6, 1.2), size: R(26, 64), kind: "puff", hue: 0 }), s);
        add(n, () => ({ x: mouth[0] + R(-20, 20), y: mouth[1] - R(0, 30), vx: R(-90, 90), vy: R(-330, -120), life: R(0.5, 1), size: R(3, 7), kind: "star", hue: R(188, 222) }), s);
      }
      if (come >= 1 && !burst) { burst = true; add(46, () => { const a = R(0, 6.3), v = R(90, 420); return { x: size[0] / 2 + Math.cos(a) * 46, y: size[1] * 0.46 + Math.sin(a) * 60, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: R(0.6, 1.3), size: R(3, 9), kind: "star", hue: R(186, 224) }; }, s); }
      if (burst && !out && Math.random() < 0.09) add(1, () => ({ x: size[0] * R(0.25, 0.8), y: size[1] * R(0.6, 0.95), vx: R(-10, 10), vy: R(-34, -12), life: R(0.9, 1.7), size: R(3, 6), kind: "star", hue: R(186, 218) }), s);
      dots = dots.filter((d) => s - d.born < d.life);
      for (const d of dots) { d.x += d.vx * dt; d.y += d.vy * dt; d.vx *= 1 - 1.6 * dt; d.vy *= 1 - 1.6 * dt; }
      for (const d of dots) if (d.kind === "puff") { const k = (s - d.born) / d.life, r = d.size * (0.5 + k); c.globalAlpha = (1 - k) * Math.min(1, k * 6); c.drawImage(puff, d.x - r, d.y - r, r * 2, r * 2); }
      c.globalAlpha = 1;
      const ring = (s - 0.35 - OUT) / 0.6;
      if (ring > 0 && ring < 1) { c.strokeStyle = `rgba(80,200,255,${0.7 * (1 - ring)})`; c.lineWidth = 5 * (1 - ring); c.beginPath(); c.ellipse(size[0] / 2, size[1] * 0.5, 30 + ring * size[0] * 0.44, 30 + ring * size[1] * 0.4, 0, 0, 7); c.stroke(); }

      art.draw({ t: s, p, wave, hand: Math.sin(s * 1.7 + 1) * 0.05 + (talking ? Math.sin(s * 7) * 0.05 : 0), talk: talking ? Math.abs(Math.sin(s * 13)) : 0, blink, lean, box: [(size[0] - fig[0]) / 2, 40 + Math.sin(s * 1.5) * 5, fig[0], fig[1]], mouth, size });
      c.drawImage(art.canvas, 0, 0, size[0], size[1]);
      for (const d of dots) if (d.kind === "star") { const k = (s - d.born) / d.life; c.globalAlpha = 1 - k * k; c.fillStyle = `hsl(${d.hue} 100% 58%)`; star(c, d.x, d.y, d.size * (1 - k * 0.4), k * 1.6); }
      c.globalAlpha = 1;
      if (out > IN + 0.5) { alive = false; cancelAnimationFrame(raf); setLeft(true); }
    };
    image.onload = () => {
      if (!alive) return;
      art = quiet || !c ? null : drawer(image, scale);
      if (!art) { setStill(true); setLetters(says.length); return; }
      box.width = Math.round(size[0] * scale); box.height = Math.round(size[1] * scale);
      clock.current = { start: performance.now(), leave: 0 };
      addEventListener("pointermove", look, { passive: true });
      raf = requestAnimationFrame(frame);
    };
    image.onerror = () => alive && setLeft(true);
    image.src = PICTURE;
    return () => { alive = false; cancelAnimationFrame(raf); removeEventListener("pointermove", look); art?.free(); };
  }, [says]);

  useEffect(() => { if (still && leaving) setLeft(true); }, [still, leaving]); // eslint-disable-line react-hooks/set-state-in-effect
  useEffect(() => { if (left && !chat) done.current(); }, [left, chat]);
  // Nobody answered: he goes by himself, unless the pointer or the keyboard is on him.
  const ready = letters >= says.length;
  useEffect(() => { if (!ready || leaving) return; const id = setInterval(() => { if (!over.current) leave(); }, 25000); return () => clearInterval(id); }, [ready, leaving, leave]);

  return (
    <>
      {!left && (
        <section aria-label="Helper" className={cn("no-print pointer-events-none fixed right-0 z-[35] h-[307px] w-[248px] lg:h-[424px] lg:w-[336px]", lift)}
          onPointerEnter={() => { over.current = true; }} onPointerLeave={() => { over.current = false; }} onFocus={() => { over.current = true; }} onBlur={() => { over.current = false; }} onKeyDown={(e) => { if (e.key === "Escape") leave(); }}>
          {still
            // eslint-disable-next-line @next/next/no-img-element
            ? <img src={PICTURE} alt="" className="absolute inset-x-9 top-10 animate-fade" />
            : <canvas ref={canvas} aria-hidden className="absolute inset-0 size-full" />}
          {letters >= 0 && !leaving && <>
            <button type="button" onClick={open} aria-label="Open the assistant" className="pointer-events-auto absolute left-[32%] top-[14%] h-[62%] w-[38%] cursor-pointer rounded-xl" />
            <div className="pointer-events-auto absolute right-[63%] top-[3%] w-44 origin-bottom-right animate-pop rounded-xl rounded-br-sm border bg-bg p-3 shadow-lift lg:w-52 lg:p-3.5">
              <button type="button" onClick={leave} aria-label="Close the helper" className="absolute -left-2.5 -top-2.5 grid size-7 place-items-center rounded-full border bg-bg text-muted shadow-sm hover:text-ink"><X className="size-4" aria-hidden /></button>
              <p className="text-balance text-sm leading-snug"><span role="status" className="sr-only">{says}</span><span aria-hidden>{says.slice(0, letters)}<span className="opacity-0">{says.slice(letters)}</span></span></p>
              <Button size="sm" block className="mt-2.5" onClick={open}><Sparkles className="size-4" aria-hidden />Yes, help me</Button>
            </div>
          </>}
        </section>
      )}
      <Overlay open={chat} onOpenChange={setChat} title="Ask about parts and projects" side="right" className="w-[min(100vw,30rem)]"><Assistant panel face={FACE} /></Overlay>
    </>
  );
}
