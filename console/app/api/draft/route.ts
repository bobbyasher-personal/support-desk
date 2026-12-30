import { NextResponse } from "next/server";
import { setDraftStatus, addDraft, GateError } from "@/lib/store";
export const dynamic = "force-dynamic";
export async function POST(req: Request) {
  const b = await req.json();
  try {
    if (b.op === "decide") {
      if (!["approved", "declined"].includes(b.status))
        return NextResponse.json({ ok: false, error: "status must be approved|declined" }, { status: 400 });
      return NextResponse.json({ ok: true, record: await setDraftStatus(b.draft_id, b.status) });
    }
    if (b.op === "revise")
      return NextResponse.json({ ok: true, record: await addDraft(b.ticket_ref, b.draft_text, b.draft_id) });
    return NextResponse.json({ ok: false, error: "unknown op" }, { status: 400 });
  } catch (e) {
    if (e instanceof GateError) return NextResponse.json({ ok: false, error: e.message }, { status: 409 });
    throw e;
  }
}
