import { expect, type Page } from "@playwright/test";

export const DOUBLE = process.env.DOUBLE_URL ?? "http://127.0.0.1:9900";
export type Outcome = "captured" | "failed" | "close" | "forged";

/** Swaps Razorpay's script for a stand-in. The payment itself is made on the test double, so our server still checks a real signature. */
export async function razorpay(page: Page, outcome: Outcome) {
  await page.route("https://checkout.razorpay.com/**", (route) => route.fulfill({
    contentType: "application/javascript",
    body: `window.Razorpay = function (o) { return { on() {}, async open() {
      window.__opened = (window.__opened || 0) + 1;
      const outcome = ${JSON.stringify(outcome)};
      if (outcome === "close") return o.modal.ondismiss();
      const r = await window.__pay(o.order_id, outcome);
      if (outcome === "failed") return o.modal.ondismiss();
      o.handler(r);
    } } }`,
  }));
  await page.exposeFunction("__pay", async (id: string, o: Outcome) => {
    const r = await (await fetch(`${DOUBLE}/v1/_test/pay`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ order_id: id, status: o === "failed" ? "failed" : "captured" }) })).json();
    return o === "forged" ? { ...r, razorpay_signature: "0".repeat(64) } : r;
  });
}

export async function addToCart(page: Page, slug: string) {
  await page.goto(`/products/${slug}`);
  await page.getByRole("button", { name: "Add to cart", exact: true }).first().click();
  await expect(page.getByText(/is in your cart/)).toBeVisible();
}

export async function guestDetails(page: Page) {
  await page.goto("/checkout");
  await page.getByLabel("Email", { exact: true }).fill(`guest-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`);
  await page.getByLabel("Full name").fill("Test Buyer");
  await page.getByLabel("Mobile number").fill("9000000001");
  await page.getByLabel("PIN code").fill("600001");
  await page.getByLabel("Town or city").fill("Chennai");
  await page.getByLabel("House, building and street").fill("1 Test Street");
  await expect(page.getByLabel("State")).not.toHaveValue("");
  await page.getByRole("button", { name: "Continue to delivery" }).click();
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await expect(page.getByRole("checkbox", { name: /I agree to the terms/ })).not.toBeChecked(); // the law does not allow a box that is ticked in advance
  await page.getByRole("checkbox", { name: /I agree to the terms/ }).check();
}

/** Staff also need a second step. The test database gives the owner the recovery codes E2E00-CODE00 to E2E00-CODE99, and each works once. */
export async function signIn(page: Page, email: string, to = "/account", recovery?: number) {
  await page.goto(`/login?next=${to}`);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill("browser-test-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  if (recovery !== undefined) { await page.getByLabel("Code from your authenticator app").fill(`E2E00-CODE${String(recovery).padStart(2, "0")}`); await page.getByRole("button", { name: "Sign in", exact: true }).click(); }
  await page.waitForURL((u) => u.pathname.startsWith(to));
}
