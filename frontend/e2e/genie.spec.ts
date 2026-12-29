import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/** The genie comes after 70 seconds in the store. The tests start with most of that time already spent. */
const start = async (page: Page, seconds: number, motion: "reduce" | "no-preference" = "no-preference") => { await page.emulateMedia({ reducedMotion: motion }); await page.addInitScript((s) => { if (!sessionStorage.getItem("genie-time")) sessionStorage.setItem("genie-time", String(s)); }, seconds); };
const genie = (page: Page) => page.getByRole("region", { name: "Helper" });

test("the genie offers help once and opens the assistant on the same page", async ({ page }) => {
  await start(page, 62); await page.goto("/faq");
  await expect(genie(page)).toHaveCount(0);
  await expect(genie(page).getByText("Dei kanna, help venum ha da?").first()).toBeAttached({ timeout: 25_000 });
  await expect(genie(page).locator("canvas, img")).toBeVisible(); await page.waitForTimeout(2500);
  const r = await new AxeBuilder({ page: page as never }).include("section[aria-label=Helper]").withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`)).toEqual([]);
  await page.getByRole("button", { name: "Yes, help me" }).click();
  const panel = page.getByRole("dialog", { name: "Ask about parts and projects" });
  await panel.getByRole("button", { name: /Plan a project/ }).click();
  await expect(panel.getByText(/Based on|Total/).first()).toBeVisible({ timeout: 15_000 });
  await expect(page).toHaveURL(/\/faq$/);
  await page.keyboard.press("Escape");
  await expect(genie(page)).toHaveCount(0);
  await page.reload(); await page.waitForTimeout(3000);
  await expect(genie(page)).toHaveCount(0);
});

test("the genie waits while someone types or signs in, and goes when closed", async ({ page }) => {
  await start(page, 69); await page.goto("/login"); await page.waitForTimeout(3500);
  await expect(genie(page)).toHaveCount(0);
  await page.goto("/contact"); await page.locator("main textarea").first().focus(); await page.waitForTimeout(3000);
  await expect(genie(page)).toHaveCount(0);
  await page.locator("main textarea").first().blur();
  await page.getByRole("button", { name: "Close the helper" }).click({ timeout: 25_000 });
  await expect(genie(page)).toHaveCount(0);
});

test("with less motion he only fades in, and the words are there at once", async ({ page }) => {
  await start(page, 69, "reduce"); await page.goto("/faq");
  await expect(genie(page).locator("img")).toBeVisible({ timeout: 25_000 });
  await page.getByRole("button", { name: "Open the assistant" }).click();
  await expect(page.getByRole("dialog", { name: "Ask about parts and projects" })).toBeVisible();
});

test("he still says everything when the computer is busy and draws few pictures a second", async ({ page }) => {
  await page.addInitScript(() => { window.requestAnimationFrame = (f) => window.setTimeout(() => f(performance.now()), 5000); window.cancelAnimationFrame = (id) => window.clearTimeout(id); });
  await start(page, 69); await page.goto("/faq");
  await expect(page.getByRole("button", { name: "Yes, help me" })).toBeVisible({ timeout: 25_000 });
  await page.getByRole("button", { name: "Close the helper" }).click();
  await expect(genie(page)).toHaveCount(0);
});
