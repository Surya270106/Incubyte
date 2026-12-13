import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { expect, test, type Page, type TestInfo } from "@playwright/test";

const adminEmail = process.env.E2E_ADMIN_EMAIL ?? "";
const adminPassword = process.env.E2E_ADMIN_PASSWORD ?? "";

function indiaFutureDateTime(daysFromNow = 2): string {
  const value = new Date(Date.now() + daysFromNow * 24 * 60 * 60 * 1000);
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(value);
  const part = (name: Intl.DateTimeFormatPartTypes) =>
    parts.find((item) => item.type === name)?.value ?? "00";
  return `${part("year")}-${part("month")}-${part("day")}T${part("hour")}:${part("minute")}`;
}

async function assertNoHorizontalOverflow(page: Page) {
  const dimensions = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
}

async function findAdminEvent(page: Page, eventName: string) {
  const eventRow = page.getByRole("listitem").filter({ hasText: eventName });
  const previousPageButton = page.getByRole("button", { name: "Previous" });
  const paginationLabel = page
    .getByRole("navigation", { name: "Admin event pages" })
    .locator("span");
  while (
    (await previousPageButton.isVisible()) &&
    (await previousPageButton.isEnabled())
  ) {
    const currentPage = await paginationLabel.innerText();
    await previousPageButton.click();
    await expect(paginationLabel).not.toHaveText(currentPage);
  }

  const nextPage = page.getByRole("button", { name: "Next" });
  await expect
    .poll(async () => (await eventRow.count()) > 0 || nextPage.isVisible())
    .toBe(true);

  while (!(await eventRow.count())) {
    if (!(await nextPage.isEnabled())) break;
    const previousPage = await paginationLabel.innerText();
    await nextPage.click();
    await expect(paginationLabel).not.toHaveText(previousPage);
  }

  await expect(eventRow).toBeVisible();
  return eventRow;
}

async function capture(page: Page, testInfo: TestInfo, name: string) {
  const pageTransition = page.locator(".main-content > div");
  if (await pageTransition.count()) {
    await expect(pageTransition).toHaveCSS("opacity", "1");
  }
  const directory =
    process.env.VISUAL_QA_OUTPUT_DIR ?? testInfo.outputPath("screenshots");
  await mkdir(directory, { recursive: true });
  await page.screenshot({ path: join(directory, `${name}.png`) });
}

test("key authenticated screens remain responsive and usable", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const suffix = Date.now().toString().slice(-8);
  const eventName = `A Long Visual Review Event Title ${suffix} with a Second Line of Editorial Copy`;
  const venueName = `Visual QA Venue with a Long Name for Narrow Screens ${suffix}`;
  const pageErrors: string[] = [];
  const normalMotionRequests = new Set<string>();
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("request", (request) => {
    const url = request.url().toLowerCase();
    if (/(?:lenis|gsap|scrolltrigger)/i.test(url)) {
      normalMotionRequests.add(url);
    }
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({
    colorScheme: "light",
    reducedMotion: "no-preference",
  });

  const referenceFile = process.env.VISUAL_REFERENCE_FILE;
  if (referenceFile) {
    await page.goto(pathToFileURL(referenceFile).href);
    await page.setViewportSize({ width: 1440, height: 900 });
    await capture(page, testInfo, "approved-reference-desktop");
    await page.setViewportSize({ width: 390, height: 844 });
  }

  await page.goto("/login");
  await expect(
    page.getByRole("heading", { name: "Welcome back" }),
  ).toBeVisible();
  await capture(page, testInfo, "login-mobile-light");
  await page.goto("/register");
  await expect(
    page.getByRole("heading", { name: "Create your account" }),
  ).toBeVisible();
  await capture(page, testInfo, "registration-mobile-light");

  await page.goto("/login");
  await page.getByLabel("Email").fill(adminEmail);
  await page.getByLabel("Password").fill(adminPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "What’s on" })).toBeVisible();
  const adminToken = await page.evaluate(() =>
    sessionStorage.getItem("incubyte.access-token"),
  );
  expect(adminToken).toBeTruthy();

  await page.getByRole("link", { name: "Manage events" }).click();
  await capture(page, testInfo, "admin-list-mobile-light");
  await page.getByRole("button", { name: "New event" }).click();
  const createDialog = page.getByRole("dialog");
  await expect(createDialog).toBeVisible();
  await capture(page, testInfo, "admin-create-dialog-mobile-light");
  const createAction = createDialog.getByRole("button", {
    name: "Create event",
  });
  await createAction.scrollIntoViewIfNeeded();
  await expect(createAction).toBeInViewport();
  await expect(
    createDialog.getByRole("heading", { name: "New event" }),
  ).toBeInViewport();
  await capture(page, testInfo, "admin-create-dialog-actions-mobile-light");
  await createDialog.evaluate((dialog) => {
    dialog.scrollTop = 0;
  });
  await createDialog.getByLabel("Event code").fill(`VQ-${suffix}`);
  await createDialog.getByLabel("Name", { exact: true }).fill(eventName);
  await createDialog.getByLabel("Venue").fill(venueName);
  await createDialog.getByLabel("Category").fill("Visual review fixture");
  await createDialog
    .getByLabel("Start date and time (IST)")
    .fill(indiaFutureDateTime());
  await createDialog.getByLabel("Ticket price (INR)").fill("499.50");
  await createDialog.getByLabel("Initial capacity").fill("3");
  await createDialog.getByRole("button", { name: "Create event" }).click();

  const eventRow = await findAdminEvent(page, eventName);
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await assertNoHorizontalOverflow(page);
    await capture(page, testInfo, `admin-list-${viewport.width}-light`);
  }
  await page.emulateMedia({ colorScheme: "dark" });
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await assertNoHorizontalOverflow(page);
    await capture(page, testInfo, `admin-list-${viewport.width}-dark`);
  }
  await expect
    .poll(() => {
      const requests = [...normalMotionRequests];
      return {
        lenis: requests.some((url) => url.includes("lenis")),
        gsap: requests.some((url) => url.includes("gsap")),
        scrollTrigger: requests.some((url) => url.includes("scrolltrigger")),
      };
    })
    .toEqual({ lenis: true, gsap: true, scrollTrigger: true });
  await page.emulateMedia({ colorScheme: "light" });

  await page.setViewportSize({ width: 390, height: 844 });
  await eventRow.getByRole("button", { name: "Edit", exact: true }).click();
  const editDialog = page.getByRole("dialog");
  await expect(editDialog).toBeVisible();
  await capture(page, testInfo, "admin-edit-dialog-mobile-light");
  await page.keyboard.press("Escape");
  await expect(editDialog).toHaveCount(0);
  await expect(
    eventRow.getByRole("button", { name: "Edit", exact: true }),
  ).toBeFocused();

  await eventRow
    .getByRole("button", { name: `Add seats to ${eventName}` })
    .click();
  const seatsDialog = page.getByRole("dialog");
  await capture(page, testInfo, "admin-add-seats-dialog-mobile-light");
  await seatsDialog.getByRole("button", { name: "Cancel" }).click();
  await eventRow.getByRole("button", { name: `Archive ${eventName}` }).click();
  const archiveDialog = page.getByRole("dialog");
  await capture(page, testInfo, "admin-archive-dialog-mobile-light");
  await archiveDialog.getByRole("button", { name: "Keep event" }).click();

  await page.goto("/events");
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await assertNoHorizontalOverflow(page);
    await capture(page, testInfo, `discovery-${viewport.width}-light`);
  }
  await page.emulateMedia({ colorScheme: "dark" });
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await assertNoHorizontalOverflow(page);
    await capture(page, testInfo, `discovery-${viewport.width}-dark`);
  }
  await page.emulateMedia({ colorScheme: "light" });

  await page.getByLabel("Event name").fill(eventName);
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(
    page.getByRole("link", { name: new RegExp(eventName) }),
  ).toBeVisible();
  await page.getByRole("link", { name: new RegExp(eventName) }).click();
  await expect(page.getByRole("heading", { name: eventName })).toBeVisible();
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await assertNoHorizontalOverflow(page);
    await capture(page, testInfo, `event-detail-${viewport.width}-light`);
  }
  await page.emulateMedia({ colorScheme: "dark" });
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await assertNoHorizontalOverflow(page);
    await capture(page, testInfo, `event-detail-${viewport.width}-dark`);
  }
  await page.emulateMedia({ colorScheme: "light" });
  await page.getByRole("button", { name: "Reserve 1 ticket" }).click();
  await expect(
    page.getByText("Booking confirmed.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "View in My bookings" }).click();
  await expect(
    page.getByRole("heading", { name: "My bookings" }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await assertNoHorizontalOverflow(page);
  await capture(page, testInfo, "bookings-mobile-light");
  const bookingRow = page
    .locator(".booking-row")
    .filter({ hasText: eventName });
  await bookingRow.getByRole("button", { name: "Cancel booking" }).click();
  const cancelDialog = page.getByRole("dialog");
  await capture(page, testInfo, "booking-cancel-dialog-mobile-light");
  await cancelDialog.getByRole("button", { name: "Keep booking" }).click();
  await page.setViewportSize({ width: 1440, height: 900 });
  await assertNoHorizontalOverflow(page);
  await capture(page, testInfo, "bookings-desktop-light");

  await page.goto("/events");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByLabel("Event name").fill(`No match ${suffix}`);
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(
    page.getByRole("heading", { name: "No events match these filters." }),
  ).toBeVisible();
  await capture(page, testInfo, "discovery-empty-mobile-light");

  await page.route("**/api/events**", (route) => route.abort());
  await page.reload();
  await expect(page.getByRole("alert")).toContainText(
    "We could not reach the service",
  );
  await capture(page, testInfo, "discovery-error-mobile-light");
  await page.unroute("**/api/events**");

  await page.getByRole("button", { name: "Sign out" }).click();
  await page.goto("/register");
  const customerEmail = `visual-${suffix}@example.com`;
  await page.getByLabel("Full name").fill("Visual Review Customer");
  await page.getByLabel("Email").fill(customerEmail);
  await page.getByLabel("Password").fill("review-only-password-2026");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toContainText("Account created");
  await page.getByLabel("Email").fill(customerEmail);
  await page.getByLabel("Password").fill("review-only-password-2026");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "What’s on" })).toBeVisible();
  await page.goto("/admin");
  await expect(
    page.getByRole("heading", { name: "Access denied" }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await capture(page, testInfo, "unauthorized-mobile-light");

  await page.evaluate(() => {
    sessionStorage.setItem("incubyte.access-token", "expired.invalid.token");
  });
  await page.reload();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("status")).toContainText("Your session expired");
  await capture(page, testInfo, "expired-session-mobile-light");
  await page.emulateMedia({ reducedMotion: "reduce" });
  expect(
    await page.evaluate(
      () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    ),
  ).toBe(true);
  await capture(page, testInfo, "expired-session-reduced-motion");
  expect(pageErrors).toEqual([]);

  const browser = page.context().browser();
  if (!browser) throw new Error("Chromium browser context is unavailable.");

  const touchContext = await browser.newContext({
    baseURL: "http://localhost:5173",
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
    colorScheme: "light",
  });
  const touchPage = await touchContext.newPage();
  const touchMotionRequests: string[] = [];
  touchPage.on("request", (request) => {
    if (request.url().toLowerCase().includes("lenis")) {
      touchMotionRequests.push(request.url());
    }
  });
  await touchPage.goto("/login");
  await touchPage.evaluate((token) => {
    if (token) sessionStorage.setItem("incubyte.access-token", token);
  }, adminToken);
  await touchPage.goto("/events");
  await expect(
    touchPage.getByRole("heading", { name: "What’s on" }),
  ).toBeVisible();
  const pointerModes = await touchPage.evaluate(() => ({
    coarse: window.matchMedia("(pointer: coarse)").matches,
    fine: window.matchMedia("(pointer: fine)").matches,
  }));
  expect(pointerModes).toEqual({ coarse: true, fine: false });
  expect(touchMotionRequests).toHaveLength(0);
  await touchContext.close();

  const reducedContext = await browser.newContext({
    baseURL: "http://localhost:5173",
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
    colorScheme: "light",
  });
  const reducedPage = await reducedContext.newPage();
  const reducedMotionRequests: string[] = [];
  reducedPage.on("request", (request) => {
    if (/(?:lenis|gsap|scrolltrigger)/i.test(request.url())) {
      reducedMotionRequests.push(request.url());
    }
  });
  await reducedPage.goto("/login");
  await reducedPage.evaluate((token) => {
    if (token) sessionStorage.setItem("incubyte.access-token", token);
  }, adminToken);
  await reducedPage.goto("/events");
  await expect(
    reducedPage.getByRole("heading", { name: "What’s on" }),
  ).toBeVisible();
  expect(
    await reducedPage.evaluate(
      () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    ),
  ).toBe(true);
  expect(reducedMotionRequests).toHaveLength(0);
  await reducedContext.close();
});
