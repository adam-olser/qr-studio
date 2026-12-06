import { test, expect } from "@playwright/test";
import { mockBackend } from "./mocks";

test.beforeEach(async ({ page }) => {
  await mockBackend(page);
  await page.goto("/");
});

test("initial empty state renders and matches snapshot", async ({ page }) => {
  await expect(page.getByText("Start by entering a URL")).toBeVisible();
  await expect(page).toHaveScreenshot("empty-state.png");
});

test("generates a QR code from a valid URL", async ({ page }) => {
  await page.locator("#url-input").fill("https://example.com");
  await page.getByRole("button", { name: /^(Generate|Update preview)$/ }).click();
  await expect(page.getByAltText("QR Code Preview")).toBeVisible({ timeout: 10000 });
  await expect(page).toHaveScreenshot("generated-qr.png");
});

test("shows validation feedback for an invalid URL", async ({ page }) => {
  await page.locator("#url-input").fill("not-a-valid-url");

  await expect(page.getByText(/enter a valid url/i)).toBeVisible({ timeout: 10000 });
});

test("applying a preset updates the generated QR", async ({ page }) => {
  await page.locator("#url-input").fill("https://example.com");
  await page.getByRole("button", { name: /^(Generate|Update preview)$/ }).click();
  await expect(page.getByAltText("QR Code Preview")).toBeVisible({ timeout: 10000 });

  await page.getByRole("button", { name: "Ocean" }).click();
  await expect(page.getByText(/Settings changed/)).toBeVisible();
  await page.getByRole("button", { name: /^(Generate|Update preview)$/ }).click();
  await expect(page.getByAltText("QR Code Preview")).toBeVisible({ timeout: 10000 });
  await expect(page).toHaveScreenshot("preset-applied.png");
});

test("a Wi-Fi code is built from fields", async ({ page }) => {
  await page.getByRole("tab", { name: "Wi-Fi" }).click();
  await page.getByLabel("Network name").fill("Cafe");

  const request = page.waitForRequest("**/api/v1/qr/generate-form");
  await page.getByLabel("Password").fill("hunter2");
  await page.getByRole("button", { name: /^(Generate|Update preview)$/ }).click();
  const body = (await request).postData() ?? "";
  expect(body).toContain("WIFI:T:WPA;S:Cafe;P:hunter2;;");
  await expect(page.getByAltText("QR Code Preview")).toBeVisible({ timeout: 10000 });
});

test("scan check warns about a tight quiet zone", async ({ page }) => {
  await page.getByText("Size and file").click();
  await page.getByLabel("Quiet zone").press("Home");
  await expect(page.getByText(/Quiet zone 0 modules/)).toBeVisible();
});

test("downloads an SVG at the chosen size, and previews stay small", async ({ page }) => {
  const previews: string[] = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/generate-form")) previews.push(r.postData() ?? "");
  });

  await page.locator("#url-input").fill("https://example.com");
  await page.getByRole("button", { name: /^(Generate|Update preview)$/ }).click();
  await expect(page.getByAltText("QR Code Preview")).toBeVisible({ timeout: 10000 });
  // The default output is 1024 px, but the preview asks for a small, fast PNG
  expect(previews[0]).toContain('name="size"\r\n\r\n640');
  expect(previews[0]).toContain('name="compress_level"\r\n\r\n1');

  await page.getByRole("button", { name: "svg", exact: true }).click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download SVG" }).click();
  expect((await download).suggestedFilename()).toMatch(/_1024x1024\.svg$/);
  expect(previews.at(-1)).toContain('name="format"\r\n\r\nsvg');
});

test("nothing is generated until asked, and inputs never lock", async ({ page }) => {
  let generated = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/generate-form")) generated++;
  });

  await page.getByRole("tab", { name: "Contact" }).click();
  await page.getByLabel("First name").pressSequentially("Ada", { delay: 50 });
  await page.getByLabel("Last name").pressSequentially("Lovelace", { delay: 50 });
  await page.getByLabel("Phone").fill("+420123456789");
  await page.waitForTimeout(1500);
  expect(generated).toBe(0);

  await page.getByRole("button", { name: "Generate" }).click();
  await expect(page.getByAltText("QR Code Preview")).toBeVisible({ timeout: 10000 });
  // Typing during a generation is never blocked
  await page.getByLabel("First name").fill("Ada");
  await page.keyboard.type("X");
  await expect(page.getByLabel("First name")).toHaveValue("AdaX");
  expect(generated).toBe(1);
});

test("a toast says the service is waking up until the health check answers", async ({ page }) => {
  let up = false;
  await page.route("**/health/", (route) =>
    up
      ? route.fulfill({ status: 200, contentType: "application/json", body: '{"status":"ok"}' })
      : route.abort()
  );
  await page.goto("/");

  const toast = page.getByRole("status").filter({ hasText: "Service is waking up" });
  await expect(toast).toBeVisible();
  up = true;
  await expect(toast).toBeHidden({ timeout: 15000 });
});
