// Demo sandbox (S8, Dec 30, 2026): seeded fake data, full interaction,
// throwaway in-memory store. DEMO_MODE=1 deployments hold NO backend
// token and NO database credentials — writes can only land here.
// Resets on restart/redeploy or via POST /api/reset.
export const isDemo = () => process.env.DEMO_MODE === "1";

function seed(): any {
  return {
    orders: {
      "ORD-DEMO-1": { item: "wireless earbuds (demo)", price: 59.99, status: "delivered" },
      "ORD-DEMO-2": { item: "standing desk mat (demo)", price: 44.99, status: "delivered" },
      "ORD-DEMO-3": { item: "ceramic mug set (demo)", price: 32.5, status: "in transit - delayed" },
    },
    pending_actions: [
      { action_id: "PEND-DEMO-1", type: "refund", order_id: "ORD-DEMO-2",
        item: "standing desk mat (demo)", amount: 44.99,
        reason: "item arrived damaged - permanent curl, unusable (demo ticket)",
        status: "awaiting approval" },
      { action_id: "PEND-DEMO-2", type: "refund", order_id: "ORD-DEMO-1",
        item: "wireless earbuds (demo)", amount: 59.99,
        reason: "left earbud dead on arrival (demo ticket)",
        status: "awaiting approval" },
    ],
    drafts: [
      { draft_id: "DRAFT-DEMO-1", ticket_ref: "ORD-DEMO-3",
        draft_text: "Thanks for your patience — your mug set is delayed at the regional hub. Per our late-package policy you can choose a full refund or a free reshipment. Which would you prefer? (Demo draft — edit me, then approve or decline.)",
        revision_of: null, status: "awaiting human approval" },
      { draft_id: "DRAFT-DEMO-2", ticket_ref: "ORD-DEMO-1",
        draft_text: "Sorry about the dead earbud. A refund of $59.99 is prepared and waiting at the approval gate — once approved, the receipt lands below. (Demo draft.)",
        revision_of: null, status: "awaiting human approval" },
    ],
    refunds: [],
    help_articles: [
      { id: "demo-late-package", title: "Late or lost packages (demo)",
        body: "If a package is more than 7 days past its estimated delivery date, the customer may choose a full refund or a free reshipment." },
      { id: "demo-damaged", title: "Damaged on arrival (demo)",
        body: "Damaged items are refunded in full after human approval; a read-back receipt is written for every refund." },
    ],
  };
}

const g = globalThis as any;
export function demoStore(): any {
  if (!g.__sdDemoStore) g.__sdDemoStore = seed();
  return g.__sdDemoStore;
}
export function resetDemo() {
  g.__sdDemoStore = seed();
  g.__sdDemoSettings = null;
}
export function demoSettings(): any {
  return g.__sdDemoSettings || null;
}
export function setDemoSettings(s: any) { g.__sdDemoSettings = s; return s; }
