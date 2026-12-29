import { readFile } from "node:fs/promises";
import path from "node:path";
import { ImageResponse } from "next/og";
import { getStore, SITE } from "@/lib/server";

export const dynamic = "force-dynamic";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "Robotics and electronics store";
export default async function Image() {
  const own = (await getStore()).artwork.pictures.share;
  if (own) return Response.redirect(new URL(own, SITE), 307);
  const [{ branding: b }, photo] = await Promise.all([getStore(), readFile(path.join(process.cwd(), "public/studio/share.jpg"), "base64")]);
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", display: "flex", background: "#0b1424", color: "white" }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- next/image does not work in a generated picture */}
      <img src={`data:image/jpeg;base64,${photo}`} alt="" width={1200} height={630} style={{ position: "absolute", inset: 0 }} />
      <div style={{ position: "absolute", inset: 0, display: "flex", background: "linear-gradient(90deg, #0b1424 0%, rgba(11,20,36,0.88) 42%, rgba(11,20,36,0) 74%)" }} />
      <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", padding: 80 }}><div style={{ width: 72, height: 10, background: b.color_primary, display: "flex" }} /><div style={{ fontSize: 84, fontWeight: 700, marginTop: 34, letterSpacing: -3 }}>{b.name}</div><div style={{ fontSize: 34, color: "#c3cee2", marginTop: 6, maxWidth: 560 }}>{b.tagline}</div></div>
    </div>, size);
}
