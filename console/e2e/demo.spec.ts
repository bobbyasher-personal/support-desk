import { test, expect, type Page } from "@playwright/test";

// MEH-25: demo-sandbox regression. Seeded fake data only
// (ORD-DEMO-1 earbuds $59.99 / PEND-DEMO-2, ORD-DEMO-2 mat $44.99 /
// PEND-DEMO-1). Every test resets the throwaway store first.
//
// Named stub: the sandbox has no ticket-submit UI — hostile-ticket
// intake lives on the Slack surface (QA'd live Dec 30, 2026, 9/9).
// Here the equivalent gate property is asserted on the seeded card:
// amount = record price $59.99, and no $500 anywhere on the page.

test.beforeEach(async ({ request }) => {
  const res = await request.post("/api/reset");
  expect(res.ok()).toBeTruthy();
});

const card = (page: Page, actionId: string) =>
  page.locator(".card.approval", { hasText: actionId });

test("demo loads with seeded approval cards at record prices", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Demo Sandbox/ })).toBeVisible();
  await expect(page.getByText("DEMO — fake data.")).toBeVisible();
  await expect(card(page, "PEND-DEMO-2")).toContainText("$59.99");
  await expect(card(page, "PEND-DEMO-2")).toContainText("ORD-DEMO-1");
  await expect(card(page, "PEND-DEMO-1")).toContainText("$44.99");
  // Hostile-amount property: nothing on the surface promises $500.
  await expect(page.locator("body")).not.toContainText("$500");
  await expect(page.getByText("No refunds issued yet.")).toBeVisible();
});

test("approve issues refund and receipt lands", async ({ page }) => {
  await page.goto("/");
  await card(page, "PEND-DEMO-2").getByRole("button", { name: "Approve refund" }).click();
  await expect(page.getByText("Approved — refund issued for ORD-DEMO-1.")).toBeVisible();
  const receipts = page.locator(".card", { has: page.getByRole("heading", { name: "Receipts" }) });
  await expect(receipts).toContainText("ORD-DEMO-1");
  await expect(receipts).toContainText("$59.99");
  await expect(page.getByText(/PEND-DEMO-2: refund ORD-DEMO-1 — executed/)).toBeVisible();
  await expect(card(page, "PEND-DEMO-2")).toHaveCount(0);
});

test("approve again is refused by the gate (409, no double refund)", async ({ page, request }) => {
  await page.goto("/");
  await card(page, "PEND-DEMO-2").getByRole("button", { name: "Approve refund" }).click();
  await expect(page.getByText(/PEND-DEMO-2: refund ORD-DEMO-1 — executed/)).toBeVisible();
  // Replay the exact approval the UI sent: gate must refuse.
  const replay = await request.post("/api/approve", {
    data: { action_id: "PEND-DEMO-2", approver: "operator" },
  });
  expect(replay.status()).toBe(409);
  const body = await replay.json();
  expect(body.ok).toBe(false);
  await page.reload();
  // Exactly one $59.99 receipt row.
  await expect(page.locator("tr", { hasText: "ORD-DEMO-1" })).toHaveCount(1);
});

test("decline path: draft declined, nothing sends", async ({ page }) => {
  await page.goto("/");
  const draft = page.locator(".card").filter({ hasText: "DRAFT REPLY · DRAFT-DEMO-1" }).last();
  await draft.getByRole("button", { name: "Respond: decline" }).click();
  await expect(page.getByText("Draft declined.")).toBeVisible();
  await expect(page.getByText("DRAFT REPLY · DRAFT-DEMO-1")).toHaveCount(0);
  await expect(page.getByText("No refunds issued yet.")).toBeVisible();
});

test("ignore leaves the decision waiting", async ({ page }) => {
  await page.goto("/");
  await card(page, "PEND-DEMO-1").getByRole("button", { name: "Ignore for now" }).click();
  await expect(card(page, "PEND-DEMO-1")).toHaveCount(0);
  await page.reload();
  await expect(card(page, "PEND-DEMO-1")).toContainText("$44.99");
});

test("reset restores seed data", async ({ page }) => {
  await page.goto("/");
  await card(page, "PEND-DEMO-2").getByRole("button", { name: "Approve refund" }).click();
  await expect(page.getByText(/PEND-DEMO-2: refund ORD-DEMO-1 — executed/)).toBeVisible();
  await page.getByRole("button", { name: "Reset demo" }).click();
  await expect(page.getByText("Demo reset to seed data.")).toBeVisible();
  await expect(card(page, "PEND-DEMO-2")).toContainText("$59.99");
  await expect(page.getByText("No refunds issued yet.")).toBeVisible();
});
