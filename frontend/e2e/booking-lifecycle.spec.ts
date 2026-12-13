import { expect, test, type Page } from "@playwright/test";

const adminEmail = process.env.E2E_ADMIN_EMAIL ?? "";
const adminPassword = process.env.E2E_ADMIN_PASSWORD ?? "";

function indiaFutureDateTime(daysFromNow = 1): string {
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

async function signInAsAdmin(page: Page) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(adminEmail);
  await page.getByLabel("Password").fill(adminPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("link", { name: "Manage events" })).toBeVisible();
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

async function createEvent(
  page: Page,
  eventName: string,
  eventCode: string,
  venue = "Incubyte Studio",
) {
  await page.getByRole("link", { name: "Manage events" }).click();
  await page.getByRole("button", { name: "New event" }).click();
  await page.getByLabel("Event code").fill(eventCode);
  await page.getByLabel("Name", { exact: true }).fill(eventName);
  await page.getByLabel("Venue").fill(venue);
  await page.getByLabel("Category").fill("Community");
  await page
    .getByLabel("Start date and time (IST)")
    .fill(indiaFutureDateTime());
  await page.getByLabel("Ticket price (INR)").fill("499.50");
  await page.getByLabel("Initial capacity").fill("2");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Create event" })
    .click();
  await findAdminEvent(page, eventName);
}

test("admin creates, edits, adds seats, and archives an upcoming event", async ({
  page,
}) => {
  const suffix = Date.now().toString().slice(-8);
  const eventCode = `E2E-${suffix}`;
  const eventName = `E2E Event ${suffix}`;
  const revisedName = `${eventName} Updated`;

  await signInAsAdmin(page);
  await createEvent(page, eventName, eventCode);
  const eventRow = page.getByRole("listitem").filter({ hasText: eventName });
  await eventRow.getByRole("button", { name: "Edit" }).click();
  await page.getByLabel("Name", { exact: true }).fill(revisedName);
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText(revisedName, { exact: true })).toBeVisible();

  const revisedEventRow = page
    .getByRole("listitem")
    .filter({ hasText: revisedName });
  await revisedEventRow
    .getByRole("button", { name: `Add seats to ${revisedName}` })
    .click();
  const addSeatsDialog = page.getByRole("dialog");
  await addSeatsDialog.getByLabel("Additional seats").fill("2");
  await addSeatsDialog.getByRole("button", { name: "Add seats" }).click();
  await expect(
    revisedEventRow.getByText("4 / 4", { exact: true }),
  ).toBeVisible();

  await revisedEventRow
    .getByRole("button", { name: `Archive ${revisedName}` })
    .click();
  const archiveDialog = page.getByRole("dialog");
  await expect(archiveDialog).toContainText("Existing bookings are retained");
  await archiveDialog.getByRole("button", { name: "Archive event" }).click();
  await expect(page.getByText(revisedName, { exact: true })).toHaveCount(0);
});

test("a customer registers, books, and cancels through the real API", async ({
  page,
}) => {
  const suffix = Date.now().toString().slice(-8);
  const eventName = `E2E Booking ${suffix}`;
  const eventCode = `BK-${suffix}`;
  await signInAsAdmin(page);
  await createEvent(page, eventName, eventCode);
  await page.getByRole("button", { name: "Sign out" }).click();

  const customerEmail = `visitor-${suffix}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("E2E Visitor");
  await page.getByLabel("Email").fill(customerEmail);
  await page.getByLabel("Password").fill("correct horse battery staple");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toContainText("Account created");
  await page.getByLabel("Email").fill(customerEmail);
  await page.getByLabel("Password").fill("correct horse battery staple");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "What’s on" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Manage events" })).toHaveCount(
    0,
  );
  await page.reload();
  await expect(page.getByRole("heading", { name: "What’s on" })).toBeVisible();
  await page.goto("/admin");
  await expect(
    page.getByRole("heading", { name: "Access denied" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "New event" })).toHaveCount(0);
  await page.goto("/events");
  await page.getByLabel("Event name").fill(eventName);
  await page.getByRole("button", { name: "Apply filters" }).click();

  await page.getByRole("link", { name: new RegExp(eventName) }).click();
  await expect(page.getByRole("heading", { name: eventName })).toBeVisible();
  await page.getByRole("button", { name: /Reserve 1 ticket/ }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Booking confirmed." }),
  ).toBeVisible();
  await page.getByRole("link", { name: "View in My bookings" }).click();
  await expect(page.getByText(eventName, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Cancel booking" }).click();
  const cancelDialog = page.getByRole("dialog");
  await cancelDialog.getByRole("button", { name: "Cancel booking" }).click();
  await expect(page.getByRole("heading", { name: /Cancelled/ })).toBeVisible();
});

test("a rejected restored session is cleared and sent back to login", async ({
  page,
}) => {
  await page.addInitScript(() => {
    sessionStorage.setItem("incubyte.access-token", "expired.invalid.token");
  });
  await page.goto("/events");

  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("status")).toContainText("Your session expired");
  expect(
    await page.evaluate(() => sessionStorage.getItem("incubyte.access-token")),
  ).toBeNull();
});

test("event name and venue filters combine with AND semantics", async ({
  page,
}) => {
  const suffix = Date.now().toString().slice(-8);
  await signInAsAdmin(page);
  await createEvent(
    page,
    `Name Needle ${suffix}`,
    `FN-${suffix}`,
    `Other Venue ${suffix}`,
  );
  await createEvent(
    page,
    `Other Title ${suffix}`,
    `FV-${suffix}`,
    `Venue Needle ${suffix}`,
  );

  await page.goto("/events");
  await page.getByLabel("Event name").fill("Needle");
  await page.getByLabel("Venue").fill("Needle");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(
    page.getByRole("heading", { name: "No events match these filters." }),
  ).toBeVisible();
});

test("an ambiguous booking failure is not automatically replayed", async ({
  page,
}) => {
  const suffix = Date.now().toString().slice(-8);
  const eventName = `E2E Ambiguous ${suffix}`;
  await signInAsAdmin(page);
  await createEvent(page, eventName, `AM-${suffix}`);

  await page.goto("/events");
  await page.getByLabel("Event name").fill(eventName);
  await page.getByRole("button", { name: "Apply filters" }).click();
  await page.getByRole("link", { name: new RegExp(eventName) }).click();

  let bookingPosts = 0;
  await page.route("**/api/events/*/book", async (route) => {
    if (route.request().method() === "POST") {
      bookingPosts += 1;
      await route.abort();
    } else {
      await route.continue();
    }
  });
  await page.getByRole("button", { name: "Reserve 1 ticket" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "Check My bookings before trying again.",
  );
  await expect(
    page.getByRole("link", { name: "Check My bookings" }),
  ).toHaveAttribute("href", "/bookings");
  expect(bookingPosts).toBe(1);
});

test("another user cannot see or cancel an owned booking", async ({ page }) => {
  const suffix = Date.now().toString().slice(-8);
  const eventName = `E2E Owner Scoped ${suffix}`;
  await signInAsAdmin(page);
  await createEvent(page, eventName, `OWN-${suffix}`);

  await page.goto("/events");
  await page.getByLabel("Event name").fill(eventName);
  await page.getByRole("button", { name: "Apply filters" }).click();
  await page.getByRole("link", { name: new RegExp(eventName) }).click();
  const bookingResponse = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/book"),
  );
  await page.getByRole("button", { name: "Reserve 1 ticket" }).click();
  const created = await bookingResponse;
  expect(created.status()).toBe(201);
  const booking = (await created.json()) as { id: string };

  await page.getByRole("button", { name: "Sign out" }).click();
  await page.goto("/register");
  const customerEmail = `owner-denial-${suffix}@example.com`;
  const customerPassword = "owner-denial-password-2026";
  await page.getByLabel("Full name").fill("Owner Scope Review");
  await page.getByLabel("Email").fill(customerEmail);
  await page.getByLabel("Password").fill(customerPassword);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toContainText("Account created");
  await page.getByLabel("Email").fill(customerEmail);
  await page.getByLabel("Password").fill(customerPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "What’s on" })).toBeVisible();

  await page.goto("/bookings");
  await expect(
    page.getByRole("heading", { name: "No bookings yet." }),
  ).toBeVisible();
  expect(await page.getByText(eventName, { exact: true }).count()).toBe(0);
  const denial = await page.evaluate(
    async ({ bookingId }) => {
      const token = sessionStorage.getItem("incubyte.access-token");
      const response = await fetch(
        `http://localhost:8000/api/bookings/${bookingId}/cancel`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${token ?? ""}` },
        },
      );
      return { status: response.status, body: await response.json() };
    },
    { bookingId: booking.id },
  );
  expect(denial.status).toBe(404);
  expect(denial.body).toMatchObject({ error: { code: "BOOKING_NOT_FOUND" } });
  await expect(
    page.getByRole("heading", { name: "No bookings yet." }),
  ).toBeVisible();
});

test("booking history prevents event rescheduling with clear feedback", async ({
  page,
}) => {
  const suffix = Date.now().toString().slice(-8);
  const eventName = `E2E Locked Start ${suffix}`;
  await signInAsAdmin(page);
  await createEvent(page, eventName, `LOCK-${suffix}`);

  await page.goto("/events");
  await page.getByLabel("Event name").fill(eventName);
  await page.getByRole("button", { name: "Apply filters" }).click();
  await page.getByRole("link", { name: new RegExp(eventName) }).click();
  await page.getByRole("button", { name: "Reserve 1 ticket" }).click();
  await expect(
    page.getByText("Booking confirmed.", { exact: true }),
  ).toBeVisible();

  await page.getByRole("link", { name: "Manage events" }).click();
  const eventRow = await findAdminEvent(page, eventName);
  await eventRow.getByRole("button", { name: "Edit" }).click();
  await page
    .getByLabel("Start date and time (IST)")
    .fill(indiaFutureDateTime(6));
  const editDialog = page.getByRole("dialog");
  await editDialog.getByRole("button", { name: "Save changes" }).click();
  await expect(editDialog.getByRole("alert")).toContainText(
    "This event cannot be rescheduled because booking history exists.",
  );
});
