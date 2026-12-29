import type { MetadataRoute } from "next";
import { getStore } from "@/lib/server";

export const dynamic = "force-dynamic";
export default async function manifest(): Promise<MetadataRoute.Manifest> { const { branding: b } = await getStore(); return { name: b.name, short_name: b.name, description: b.tagline, start_url: "/", display: "standalone", background_color: "#ffffff", theme_color: b.color_primary, icons: [{ src: b.favicon_url || "/icon.svg", sizes: "any" }] }; }
