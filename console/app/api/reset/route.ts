import { NextResponse } from "next/server";
import { isDemo, resetDemo } from "@/lib/demo";
export const dynamic = "force-dynamic";
// Demo-only: reseeds the throwaway store. 404 outside demo mode.
export async function POST() {
  if (!isDemo()) return NextResponse.json({ ok: false, error: "not found" }, { status: 404 });
  resetDemo();
  return NextResponse.json({ ok: true });
}
