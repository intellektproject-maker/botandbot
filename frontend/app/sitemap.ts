import type { MetadataRoute } from "next";
import { get, SITE } from "@/lib/server";

export const dynamic = "force-dynamic";
type Row = { slug: string; updated_at: string };
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const d = await get<Record<"products" | "categories" | "posts" | "pages" | "projects" | "brands", Row[]>>("/sitemap", 600);
  const list = (rows: Row[], prefix: string) => rows.map((r) => ({ url: `${SITE}${prefix}${r.slug}`, lastModified: r.updated_at }));
  return [...["", "/products", "/kits", "/projects", "/project-builder", "/new-arrivals", "/best-sellers", "/offers", "/brands", "/bulk-orders", "/request-quote", "/bom", "/guides", "/faq", "/support", "/contact"].map((p) => ({ url: SITE + p })), ...list(d.categories, "/category/"), ...list(d.products, "/products/"), ...list(d.projects, "/projects/"), ...list(d.brands, "/brands/"), ...list(d.posts, "/guides/"), ...list(d.pages, "/")];
}
