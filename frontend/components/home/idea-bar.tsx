"use client";
import { ArrowRight, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";

const IDEAS = ["A robot that follows a line", "Water my plants when the soil is dry", "Switch lights from my phone", "An RFID attendance system"];

/** One question that leads to a priced, checked parts list. */
export function IdeaBar() {
  const [idea, setIdea] = useState(""), router = useRouter(), go = (x: string) => { if (x.trim().length > 2) router.push(`/project-builder?idea=${encodeURIComponent(x.trim())}`); };
  return (
    <section aria-labelledby="idea" className="wrap py-6 sm:py-8">
      <div className="grid items-center gap-x-12 gap-y-5 rounded-lg bg-navy px-5 py-7 text-white sm:px-9 sm:py-9 lg:grid-cols-[minmax(0,4fr)_minmax(0,6fr)]">
        <div><h2 id="idea" className="text-2xl sm:text-[1.875rem]">What do you want to build?</h2><p className="mt-2 max-w-md text-white/75">Say it in your own words. You get a parts list from our stock, with prices, wiring and compatibility checks.</p></div>
        <div>
          <form method="post" onSubmit={(e) => { e.preventDefault(); go(idea); }} className="flex flex-col gap-2 rounded-lg bg-white p-1.5 text-[#0b1220] focus-within:ring-3 focus-within:ring-[#5b86ff] sm:flex-row sm:items-center">
            <label className="flex min-h-11 flex-1 items-center gap-3 px-3"><Sparkles className="size-5 shrink-0 text-brand" aria-hidden /><span className="sr-only">Describe your project</span><input value={idea} onChange={(e) => setIdea(e.target.value)} maxLength={160} minLength={3} required placeholder="A robot that avoids obstacles" className="h-11 w-full bg-transparent outline-none placeholder:text-[#5b6577]" /></label>
            <Button type="submit" className="group">Plan my project<ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden /></Button>
          </form>
          <ul className="mt-3 flex flex-wrap gap-2" aria-label="Ideas to try">{IDEAS.map((x) => <li key={x}><button type="button" onClick={() => { setIdea(x); go(x); }} className="min-h-9 rounded-md border border-white/20 px-3 text-left text-sm text-white/85 transition hover:border-white/50 hover:bg-white/8 hover:text-white">{x}</button></li>)}</ul>
        </div>
      </div>
    </section>
  );
}
