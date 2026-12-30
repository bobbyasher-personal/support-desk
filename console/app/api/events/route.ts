import { readStore, backendState } from "@/lib/store";
export const dynamic = "force-dynamic";
// AG-UI-shaped event stream (RUN_STARTED / STEP_* / CUSTOM), replayed
// from current store state in plain language. NAMED STUB: this is a
// replay, not a live agent run — the swap point is here: replace the
// replay with CopilotKit runtime / AG-UI events from the live service
// (needs a model adapter + key server-side; console holds no keys).
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));
export async function GET() {
  const s = process.env.DEMO_MODE === "1" ? await readStore() : process.env.SUPPORT_DESK_BACKEND_URL ? await backendState() : await readStore();
  const steps: string[] = ["Reading the ticket and gathering the facts"];
  for (const a of s.pending || s.pending_actions || [])
    steps.push(`Prepared a ${a.type} of $${Number(a.amount).toFixed(2)} for ${a.order_id} — waiting at the approval gate`);
  for (const d of (s.allDrafts || s.drafts || []).slice(-3))
    steps.push(`Drafted a reply for ${d.ticket_ref} — waiting for your review`);
  for (const r of s.refunds || [])
    steps.push(`Refund ${r.refund_id} issued for ${r.order_id} ($${Number(r.amount).toFixed(2)}) — receipt on file`);
  const enc = new TextEncoder();
  const stream = new ReadableStream({
    async start(c) {
      const send = (e: object) => c.enqueue(enc.encode(`data: ${JSON.stringify(e)}\n\n`));
      send({ type: "RUN_STARTED", runId: "console-replay" });
      for (const [i, label] of steps.entries()) {
        send({ type: "STEP_STARTED", stepId: `step-${i}`, label });
        await sleep(350);
        send({ type: "STEP_FINISHED", stepId: `step-${i}`, label });
      }
      send({ type: "RUN_FINISHED", runId: "console-replay" });
      c.close();
    }});
  return new Response(stream, { headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache" } });
}
