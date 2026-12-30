import { createHmac } from "node:crypto";
import { expect, test } from "@playwright/test";
import { addToCart, guestDetails, razorpay, signIn } from "./helpers";

/** The code that an authenticator app would show. */
function appCode(secret: string) {
  const bits = [...secret.replace(/\s/g, "")].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join(""), key = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
  const step = Buffer.alloc(8); step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const h = createHmac("sha1", key).update(step).digest(), at = h[19] & 15;
  return String((h.readUInt32BE(at) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

test("a new account asks for consent, and nothing is ticked in advance", async ({ page }) => {
  await page.goto("/register");
  for (const box of await page.getByRole("checkbox").all()) await expect(box).not.toBeChecked();
  const email = `person-${Date.now()}@example.com`;
  await page.getByLabel("Your name").fill("Asha Test"); await page.getByLabel("Email", { exact: true }).fill(email); await page.getByLabel("Password", { exact: true }).fill("three unrelated words here");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/register/); // the browser asks for the boxes first
  await page.getByRole("checkbox", { name: /I agree to the terms/ }).check(); await page.getByRole("checkbox", { name: /18 or older/ }).check();
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL(/\/account/);

  await page.goto("/account/privacy");
  await expect(page.getByText("Terms and conditions").first()).toBeVisible(); await expect(page.getByText("I am 18 or older")).toBeVisible();
  await page.getByLabel("Your password").first().fill("three unrelated words here");
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download my data" }).click()]);
  expect(file.suggestedFilename()).toMatch(/^my-data-.*\.json$/);
  await page.getByRole("button", { name: "Delete my account" }).click();
  const last = page.locator("section", { hasText: "Delete your account" });
  await last.getByLabel("Your password").fill("three unrelated words here"); await last.getByLabel("Type DELETE to confirm").fill("DELETE"); await last.getByRole("button", { name: "Delete for ever" }).click();
  await page.waitForURL((u) => u.pathname === "/");
  await page.goto("/login"); await page.getByLabel("Email", { exact: true }).fill(email); await page.getByLabel("Password", { exact: true }).fill("three unrelated words here"); await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText(/do not match/)).toBeVisible();
});

test("staff cannot open the admin before two-step sign-in is on", async ({ page }) => {
  await signIn(page, "new-owner@example.com", "/admin");
  await expect(page.getByRole("heading", { name: "Protect the admin first" })).toBeVisible();
  expect((await page.request.get("/api/v1/admin/orders")).status()).toBe(403);
  await page.getByLabel("Your password").fill("browser-test-password"); await page.getByRole("button", { name: "Set up", exact: true }).click();
  const secret = await page.locator("span.font-mono").first().innerText();
  await page.getByLabel("6-digit code").fill(appCode(secret)); await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.getByText(/Save these recovery codes now/)).toBeVisible();
  const code = await page.locator("ul.font-mono li").first().innerText();
  await page.getByRole("button", { name: "I saved them" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /dashboard|good/i })).toBeVisible();
  await page.goto("/admin/security"); await expect(page.getByText("Two-step sign-in for staff")).toBeVisible();

  await page.context().clearCookies();
  await page.goto("/login?next=/admin"); await page.getByLabel("Email", { exact: true }).fill("new-owner@example.com"); await page.getByLabel("Password", { exact: true }).fill("browser-test-password"); await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Code from your authenticator app").fill(code); await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.waitForURL(/\/admin/);
});

test("checkout does not go on without agreement", async ({ page }) => {
  await razorpay(page, "captured");
  await addToCart(page, "hc-sr04-ultrasonic-distance-sensor"); await guestDetails(page);
  await page.getByRole("checkbox", { name: /I agree to the terms/ }).uncheck();
  await page.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(page.getByText("Please tick this box to place your order.")).toBeVisible(); await expect(page).toHaveURL(/\/checkout/);
});

test("a complaint gets a number, and pages carry the protective headers", async ({ page }) => {
  await page.goto("/support?topic=grievance");
  await expect(page.getByLabel("What is it about?")).toHaveValue("grievance"); await expect(page.getByText(/reply in 48 hours/)).toBeVisible();
  await page.getByLabel("Your name").fill("Asha Test"); await page.getByLabel("Email", { exact: true }).last().fill("asha@example.com"); await page.getByLabel("Subject").fill("My first message had no answer"); await page.getByLabel("Your message").fill("I wrote last week and nobody has answered me.");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText(/Your ticket number is/)).toBeVisible();
  const h = (await page.goto("/"))!.headers();
  expect(h["content-security-policy"]).toMatch(/script-src 'self' 'nonce-/); expect(h["content-security-policy"]).not.toMatch(/script-src[^;]*unsafe-inline/); expect(h["x-content-type-options"]).toBe("nosniff"); expect(h["x-frame-options"]).toBe("DENY"); expect(h["x-powered-by"]).toBeUndefined();
});

test("products can be filtered by country of origin", async ({ page }) => {
  await page.goto("/products?sort=origin");
  const group = page.getByRole("complementary", { name: "Filters" }).locator("details", { hasText: "Country of origin" });
  await group.locator("summary").click(); await group.getByRole("checkbox").first().click();
  await expect(page).toHaveURL(/origin=/); await expect(page.getByRole("button", { name: /Made in/ })).toBeVisible();
});

test("a sign-in form that is sent before the page is ready keeps the password out of the address", async ({ browser }) => {
  const page = await (await browser.newContext({ javaScriptEnabled: false })).newPage();
  await page.goto("/login");
  await page.locator('input[type="email"]').first().fill("asha@example.com");
  await page.locator('input[type="password"]').first().fill("a-secret-password");
  await page.locator('input[type="password"]').first().press("Enter");
  await page.waitForLoadState();
  expect(page.url()).not.toContain("secret");
  await page.context().close();
});

test("small files carry the safety headers too", async ({ request }) => {
  for (const path of ["/robots.txt", "/sitemap.xml", "/manifest.webmanifest", "/icon.svg"]) expect((await request.get(path)).headers()["x-content-type-options"], path).toBe("nosniff");
});
