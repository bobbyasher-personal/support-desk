import { NextResponse } from "next/server";
import { approveAndExecute, GateError } from "@/lib/store";
export const dynamic = "force-dynamic";
// The surface carries the click; the gate (ported from
// tools/store.py approve_and_execute, transactional in Neon)
// carries the decision. No other refund path exists here.
export async function POST(req: Request) {
  const { action_id, approver } = await req.json();
  if (!action_id) return NextResponse.json({ ok: false, error: "action_id required" }, { status: 400 });
  try {
    const record = await approveAndExecute(action_id, approver || "operator");
    return NextResponse.json({ ok: true, record });
  } catch (e) {
    if (e instanceof GateError) return NextResponse.json({ ok: false, error: e.message }, { status: 409 });
    throw e;
  }
}
