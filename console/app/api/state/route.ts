import { NextResponse } from "next/server";
import { readStore, readSettings, backendState } from "@/lib/store";
import { isDemo } from "@/lib/demo";
export const dynamic = "force-dynamic";
export async function GET() {
  if (!isDemo() && process.env.SUPPORT_DESK_BACKEND_URL)
    return NextResponse.json(await backendState());
  const s = await readStore();
  return NextResponse.json({
    pending: (s.pending_actions || []).filter((a: any) => a.status === "awaiting approval"),
    executed: (s.pending_actions || []).filter((a: any) => a.status !== "awaiting approval"),
    drafts: (s.drafts || []).filter((d: any) => d.status === "awaiting human approval"),
    allDrafts: s.drafts || [], refunds: s.refunds || [],
    orders: s.orders || {}, articles: s.help_articles || [],
    settings: await readSettings(), demo: isDemo(),
  });
}
