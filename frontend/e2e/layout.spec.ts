import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { signIn } from "./helpers";

/** Every kind of page at four widths: nothing sticks out sideways, one main heading, no script errors, and no accessibility faults that axe can find. */
const STORE = ["/", "/products", "/category/sensors", "/products/hc-sr04-ultrasonic-distance-sensor", "/products/build-your-own-robot-kit", "/kits", "/search?q=motor", "/projects", "/projects/line-follower-robot", "/project-builder", "/assistant", "/bom", "/bulk-orders",
  "/compare", "/cart", "/checkout", "/track", "/login", "/register", "/support", "/faq", "/about", "/guides", "/brands", "/wishlist", "/contact", "/privacy-policy", "/terms-and-conditions", "/grievance-redressal", "/cancellation-policy", "/no-such-page"];
const ACCOUNT = ["/account", "/account/orders", "/account/addresses", "/account/invoices", "/account/projects", "/account/security", "/account/privacy", "/account/support"];
const ADMIN = ["/admin", "/admin/orders", "/admin/products", "/admin/products/new", "/admin/products/import", "/admin/inventory", "/admin/customers", "/admin/images", "/admin/settings", "/admin/reports", "/admin/setup", "/admin/security", "/admin/tickets", "/admin/r/coupons", "/admin/ai"];
const WIDTHS = [360, 768, 1024, 1440];

async function check(page: Page, path: string, dark = false) {
  const errors: string[] = [];
  const log = (m: { type(): string; text(): string }) => { if (m.type() === "error" && !/status of 404/.test(m.text())) errors.push(m.text()); }, crash = (e: Error) => errors.push(e.message);
  page.on("console", log); page.on("pageerror", crash);
  await page.goto(path); await page.waitForLoadState("networkidle");
  if (dark) { await page.evaluate(() => { localStorage.setItem("theme", "dark"); }); await page.reload(); await page.waitForLoadState("networkidle"); }
  for (const width of dark ? [1440] : WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForFunction((w) => innerWidth === w, width); await page.waitForTimeout(150); // lets panels that slide with the width settle
    const wide = await page.evaluate(() => { const w = document.documentElement.clientWidth; return document.documentElement.scrollWidth > w + 1 ? [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > w + 1 && !e.closest("[class*=overflow]")).slice(0, 3).map((e) => e.outerHTML.slice(0, 160)) : []; });
    expect.soft(wide, `${path} is too wide at ${width}`).toEqual([]);
    if (width === 360 || width === 1440) {
      const r = await new AxeBuilder({ page: page as never }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      expect.soft(r.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.target} ${n.any[0]?.message ?? ""}`).join(" | ")}`), `${path} at ${width}${dark ? ", dark" : ""}`).toEqual([]);
    }
  }
  expect.soft(await page.getByRole("heading", { level: 1 }).count(), `${path} main headings`).toBe(1);
  expect.soft(errors, `${path} errors`).toEqual([]);
  page.off("console", log); page.off("pageerror", crash);
}

const parts = <T,>(list: T[], n: number) => Array.from({ length: Math.ceil(list.length / n) }, (_, i) => list.slice(i * n, i * n + n));
test.skip(({ isMobile }) => !!isMobile, "sets its own widths");
for (const some of parts(STORE, 4)) test(`store: ${some.join(" ")}`, async ({ page }) => { for (const p of some) await check(page, p); });
for (const some of parts(["/", "/category/sensors", "/products/hc-sr04-ultrasonic-distance-sensor", "/products/build-your-own-robot-kit", "/projects/line-follower-robot", "/cart", "/track", "/assistant"], 4)) test(`dark: ${some.join(" ")}`, async ({ page }) => { for (const p of some) await check(page, p, true); });
test("account pages", async ({ page }) => { test.setTimeout(120_000); await signIn(page, "maker@example.com"); for (const p of ACCOUNT) await check(page, p); });
for (const [n, some] of parts(ADMIN, 4).entries()) test(`admin: ${some.join(" ")}`, async ({ page }, info) => { test.setTimeout(120_000); await signIn(page, "owner@example.com", "/admin", n + info.retry * 10); for (const p of some) await check(page, p); });
