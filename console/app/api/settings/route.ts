import { NextResponse } from "next/server";
import { readSettings, writeSettings } from "@/lib/store";
export const dynamic = "force-dynamic";
export async function GET() { return NextResponse.json(await readSettings()); }
export async function POST(req: Request) {
  const b = await req.json();
  // Autonomy dial is a stored setting only: enforcement (auto-approve
  // under threshold) is NOT wired — the gate still asks for every
  // refund/send until that change passes the eval gate. Named stub.
  return NextResponse.json(await writeSettings({ autonomy: b.autonomy }));
}
