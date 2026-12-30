import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { isAuthed } from "@/lib/auth";
// Every page and API is gated; only the login page + login API are open.
export function proxy(req: NextRequest) {
  const { pathname } = req.nextUrl;
  // Demo sandbox: public by design, fake data only, no backend token.
  if (process.env.DEMO_MODE === "1") return NextResponse.next();
  // Operator: Vercel deployment protection (SSO, team-only) is the gate
  // in front of this app; CONSOLE_AUTH=vercel-sso is set only on the
  // SSO-protected project, so no second password prompt.
  if (process.env.CONSOLE_AUTH === "vercel-sso") return NextResponse.next();
  if (pathname === "/login" || pathname === "/api/login") return NextResponse.next();
  if (isAuthed(req.headers.get("cookie"))) return NextResponse.next();
  if (pathname.startsWith("/api/"))
    return NextResponse.json({ ok: false, error: "unauthorized" }, { status: 401 });
  const url = req.nextUrl.clone();
  url.pathname = "/login";
  return NextResponse.redirect(url);
}
export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"] };
