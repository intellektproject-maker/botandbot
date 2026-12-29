"use client";
import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/format";
import { useShop } from "./provider";

const load = () => import("./genie-stage");
const Stage = dynamic(load, { ssr: false });
const AWAY = /^\/(assistant|checkout|order|login|register|reset-password|verify-email|quotations)/;
const OFF = { enabled: false, seconds: 70, message: "" }; // while the API is still on a version without him
const keep = (k: string, v?: string) => { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch { /* private browsing: the count starts again on a reload */ } return null; };

/** Offers help once in a visit, after the visitor has used the store for a while. Only time with the page on the screen counts.
 *  He never comes while someone pays, signs in, types, or has a panel open. Time, words and on or off are in the admin under Settings, Assistant. */
export function Genie() {
  const { store, compare } = useShop(), { enabled, helper = OFF } = store.assistant, path = usePathname(), here = useRef(path), [on, setOn] = useState(false);
  const wait = Math.max(5, helper.seconds), active = enabled && helper.enabled && !!helper.message.trim();
  useEffect(() => { here.current = path; }, [path]);
  useEffect(() => {
    if (!active || keep("genie") === "met") return;
    let spent = Number(keep("genie-time")) || 0;
    const id = setInterval(() => {
      if (document.visibilityState !== "visible") return;
      keep("genie-time", String(++spent));
      if (spent === wait - 8) void load();
      const busy = AWAY.test(here.current) || document.querySelector("[role=dialog]") || document.activeElement?.matches("input,textarea,select");
      if (spent < wait || busy) return;
      clearInterval(id); keep("genie", "met"); setOn(true);
    }, 1000);
    return () => clearInterval(id);
  }, [active, wait]);
  if (!on) return null;
  const bar = compare.length > 0 && !/^\/(compare|cart|account|products\/)/.test(path);
  return <Stage says={helper.message.trim()} lift={cn(bar ? "bottom-34 lg:bottom-18" : "bottom-15 lg:bottom-0", AWAY.test(path) && "hidden")} gone={() => setOn(false)} />;
}
