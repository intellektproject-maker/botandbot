import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { signIn } from "./helpers";

test("the owner downloads the Excel form and adds a product with a file", async ({ page }, info) => {
  const sku = `E2E-${Date.now()}`;
  await signIn(page, "owner@example.com", "/admin", 90 + info.retry);
  await page.goto("/admin/products/import");
  for (const [button, name] of [["Download the empty form", "botandbot-product-form.xlsx"], ["Download my products", "botandbot-products.xlsx"]]) {
    const wait = page.waitForEvent("download");
    await page.getByRole("button", { name: button }).click();
    const file = await wait;
    expect(file.suggestedFilename()).toBe(name);
    expect((await readFile(await file.path())).subarray(0, 2).toString()).toBe("PK"); // a real workbook, not an error page
  }
  const upload = (text: string) => page.getByLabel("CSV or Excel file").setInputFiles({ name: "products.csv", mimeType: "text/csv", buffer: Buffer.from(text) });
  await upload(`SKU,Name,Category,Price,GST rate\n${sku},Test part,No such category,10,18\n`);
  await expect(page.getByText(/there is no category/)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Save/ })).toBeDisabled();
  await upload(`SKU,Name,Category,Price,GST rate,Stock\n${sku},Test part,Sensors,10,18,3\n`);
  await expect(page.getByText(/has no country of origin/)).toBeVisible();
  await page.getByRole("button", { name: "Save 1 change" }).click();
  await expect(page.getByText("Done")).toBeVisible();
  await page.goto(`/admin/products?q=${sku}`);
  await expect(page.getByText(sku).first()).toBeVisible();
});
