import { createHmac, timingSafeEqual } from "crypto";
// Single-operator password auth. CONSOLE_PASSWORD lives only in the
// deployment env (and a chmod-600 local file) — never in the repo.
// Session cookie = HMAC keyed by the password; rotating the password
// invalidates every session.
export const COOKIE = "sd_console_session";
export function sessionToken(): string | null {
  const pw = process.env.CONSOLE_PASSWORD;
  if (!pw) return null;
  return createHmac("sha256", pw).update("support-desk-console-session-v1").digest("hex");
}
export function checkPassword(candidate: string): boolean {
  const pw = process.env.CONSOLE_PASSWORD;
  if (!pw || !candidate) return false;
  const a = Buffer.from(candidate), b = Buffer.from(pw);
  return a.length === b.length && timingSafeEqual(a, b);
}
export function isAuthed(cookieHeader: string | null): boolean {
  const expected = sessionToken();
  if (!expected || !cookieHeader) return false;
  const m = cookieHeader.match(new RegExp(`(?:^|;\\s*)${COOKIE}=([^;]+)`));
  if (!m) return false;
  const a = Buffer.from(m[1]), b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}
