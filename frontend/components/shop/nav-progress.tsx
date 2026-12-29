"use client";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

/** A thin bar at the top while the next page loads. It shows only when the load takes long enough to notice. */
export function NavProgress() {
  const here = `${usePathname()}?${useSearchParams()}`, [from, setFrom] = useState<string | null>(null), busy = from === here;
  useEffect(() => {
    let wait: ReturnType<typeof setTimeout>;
    const start = (e: MouseEvent) => {
      const a = (e.target as Element | null)?.closest?.("a");
      if (!a || e.defaultPrevented && !a.href || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target === "_blank" || a.hasAttribute("download")) return;
      const to = new URL(a.href, location.href);
      if (to.origin !== location.origin || to.pathname.startsWith("/api/") || to.pathname + to.search === location.pathname + location.search) return;
      clearTimeout(wait); wait = setTimeout(() => setFrom(here), 140);
    };
    document.addEventListener("click", start, true);
    return () => { clearTimeout(wait); document.removeEventListener("click", start, true); };
  }, [here]);
  return <div aria-hidden className={`pointer-events-none fixed inset-x-0 top-0 z-[70] h-[3px] origin-left bg-brand dark:bg-link ${busy ? "nav-busy" : "scale-x-100 opacity-0 transition-opacity duration-300"}`} />;
}
