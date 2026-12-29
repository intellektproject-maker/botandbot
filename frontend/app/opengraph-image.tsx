import { ImageResponse } from "next/og";
import { getStore } from "@/lib/server";

export const dynamic = "force-dynamic";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "Robotics and electronics store";
export default async function Image() {
  const { branding: b } = await getStore();
  return new ImageResponse(<div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "center", padding: 90, background: "#0a1633", color: "white" }}><div style={{ display: "flex", width: 120, height: 88, borderRadius: 26, background: b.color_primary, alignItems: "center", justifyContent: "center", gap: 26 }}><div style={{ width: 20, height: 30, borderRadius: 10, background: "white" }} /><div style={{ width: 20, height: 30, borderRadius: 10, background: "white" }} /></div><div style={{ fontSize: 104, fontWeight: 700, marginTop: 36 }}>{b.name}</div><div style={{ fontSize: 40, color: "#b9c8ee", marginTop: 8 }}>{b.tagline}</div></div>, size);
}
