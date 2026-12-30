import { NextResponse } from "next/server";
import { checkPassword, sessionToken, COOKIE } from "@/lib/auth";
export const dynamic = "force-dynamic";
export async function POST(req: Request) {
  const { password } = await req.json().catch(() => ({}));
  if (!checkPassword(password || ""))
    return NextResponse.json({ ok: false, error: "wrong password" }, { status: 401 });
  const res = NextResponse.json({ ok: true });
  res.cookies.set(COOKIE, sessionToken()!, {
    httpOnly: true, secure: process.env.NODE_ENV === "production",
    sameSite: "lax", path: "/", maxAge: 60 * 60 * 24 * 30,
  });
  return res;
}
