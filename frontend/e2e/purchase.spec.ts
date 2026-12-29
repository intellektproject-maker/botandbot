import { expect, test } from "@playwright/test";
import { addToCart, guestDetails, razorpay } from "./helpers";

test("a guest searches, buys and pays online", async ({ page, isMobile }) => {
  await razorpay(page, "captured");
  await page.goto("/");
  if (isMobile) await page.getByRole("button", { name: /search for a part/i }).click();
  const box = page.getByRole("combobox").last();
  await box.fill("ultrasonic");
  await expect(page.getByRole("option").filter({ hasText: "HC-SR04" }).first()).toBeVisible();
  await box.press("Enter");
  await expect(page).toHaveURL(/\/search\?q=ultrasonic/);
  await page.getByRole("link", { name: /HC-SR04/ }).last().click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("HC-SR04");
  await page.getByRole("button", { name: "Add to cart", exact: true }).first().click();
  await expect(page.getByText(/is in your cart/)).toBeVisible();
  await guestDetails(page);
  await page.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(page).toHaveURL(/\/order\//);
  await expect(page.getByText(/payment received|paid/i).first()).toBeVisible();
});

test("cash on delivery places an order without the payment window", async ({ page }) => {
  await razorpay(page, "captured");
  await addToCart(page, "hc-sr04-ultrasonic-distance-sensor");
  await guestDetails(page);
  await page.getByLabel(/Cash on delivery/).check();
  await page.getByRole("button", { name: /^Place order for ₹/ }).click();
  await expect(page).toHaveURL(/\/order\//);
  expect(await page.evaluate(() => (window as unknown as { __opened?: number }).__opened ?? 0)).toBe(0);
});

for (const outcome of ["close", "failed", "forged"] as const) {
  test(`an order stays unpaid when the payment is ${outcome === "close" ? "closed" : outcome}`, async ({ page }) => {
    await razorpay(page, outcome);
    await addToCart(page, "hc-sr04-ultrasonic-distance-sensor");
    await guestDetails(page);
    await page.getByRole("button", { name: /^Pay ₹/ }).click();
    await expect(page).toHaveURL(/\/order\//);
    await expect(page.getByRole("button", { name: /pay (now|₹|again)|try .*again/i }).first()).toBeVisible();
    await expect(page.getByText(/payment received/i)).toHaveCount(0);
  });
}
