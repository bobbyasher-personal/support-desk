import { readFileSync, writeFileSync, mkdirSync } from "fs";
import path from "path";
import { Pool } from "pg";
import { isDemo, demoStore, demoSettings, setDemoSettings } from "./demo";

// Store access, same contract as tools/store.py:
// - DATABASE_URL set -> Neon Postgres, single-row JSONB
//   support_desk_store (id=1); writes in a transaction with
//   SELECT ... FOR UPDATE so two approvals cannot race.
// - unset -> local file (tools/store.json), dev only.
// Gate writes ported from tools/store.py, identical invariants:
// pending executes only from "awaiting approval", exactly once;
// repeat approval refused, never a second refund. Decided draft
// cannot be re-decided. No other refund path exists here.
export class GateError extends Error {}

// Deployed mode: SUPPORT_DESK_BACKEND_URL + SUPPORT_DESK_BACKEND_TOKEN
// set -> every read/write goes server-to-server to the existing
// Python service's /api/console endpoint, where the original
// tools/store.py gate runs against Neon. The console project holds
// no database credentials (Neon env vars are sensitive-type and
// cannot be copied between Vercel projects).
const backend = () => (isDemo() ? null : process.env.SUPPORT_DESK_BACKEND_URL || null); // demo never reaches real backend
async function callBackend(method: string, path: string, body?: object) {
  const r = await fetch(`${backend()}/api/console${path}`, {
    method,
    headers: { "Content-Type": "application/json",
      Authorization: `Bearer ${process.env.SUPPORT_DESK_BACKEND_TOKEN}` },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  const data = await r.json();
  if (r.status === 409) throw new GateError(data.error || "gate refused");
  if (!r.ok) throw new Error(`backend ${r.status}: ${data.error || "error"}`);
  return data;
}
export async function backendState() { return callBackend("GET", "/state"); }

const dbUrl = () => (isDemo() ? null : process.env.DATABASE_URL || null); // demo never reaches Neon
let pool: Pool | null = null;
function getPool() { if (!pool) pool = new Pool({ connectionString: dbUrl()!, max: 3 }); return pool; }
export function storePath() {
  return process.env.SUPPORT_DESK_STORE_PATH || path.join(process.cwd(), "..", "tools", "store.json");
}
const CREATE = "CREATE TABLE IF NOT EXISTS support_desk_store (id int PRIMARY KEY, data jsonb NOT NULL)";
const SELECT = "SELECT data FROM support_desk_store WHERE id = 1";
const UPSERT = "INSERT INTO support_desk_store (id, data) VALUES (1, $1::jsonb) ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data";

export async function readStore(): Promise<any> {
  if (isDemo()) return demoStore();
  if (!dbUrl()) return JSON.parse(readFileSync(storePath(), "utf-8"));
  const client = await getPool().connect();
  try {
    await client.query(CREATE);
    const r = await client.query(SELECT);
    if (r.rows.length) return r.rows[0].data;
    throw new GateError("live store row missing - refusing to seed from console");
  } finally { client.release(); }
}

export async function mutateStore<T>(fn: (store: any) => T): Promise<T> {
  if (isDemo()) return fn(demoStore());
  if (!dbUrl()) {
    const store = JSON.parse(readFileSync(storePath(), "utf-8"));
    const result = fn(store);
    writeFileSync(storePath(), JSON.stringify(store, null, 2) + "\n");
    return result;
  }
  const client = await getPool().connect();
  try {
    await client.query("BEGIN");
    await client.query(CREATE);
    const r = await client.query(SELECT + " FOR UPDATE");
    if (!r.rows.length) throw new GateError("live store row missing");
    const store = r.rows[0].data;
    const result = fn(store);
    await client.query(UPSERT, [JSON.stringify(store)]);
    await client.query("COMMIT");
    return result;
  } catch (e) {
    await client.query("ROLLBACK").catch(() => {});
    throw e;
  } finally { client.release(); }
}

export async function approveAndExecute(actionId: string, approver: string) {
  if (backend()) return (await callBackend("POST", "/approve", { action_id: actionId, approver })).record;
  return mutateStore((store) => {
    const record = (store.pending_actions || []).find((a: any) => a.action_id === actionId);
    if (!record) throw new GateError(`no pending action with id '${actionId}'`);
    if (record.status !== "awaiting approval")
      throw new GateError(`action ${actionId} is '${record.status}', not 'awaiting approval' - it cannot be executed again`);
    if (record.type !== "refund")
      throw new GateError(`action ${actionId} is a '${record.type}' - not executable here`);
    const order = store.orders[record.order_id];
    store.refunds = store.refunds || [];
    const refund = { refund_id: `REF-${String(store.refunds.length + 1).padStart(4, "0")}`,
      order_id: record.order_id, amount: record.amount, reason: record.reason,
      approved_by: approver, status: "issued" };
    store.refunds.push(refund);
    order.status = "refunded";
    record.status = "executed"; record.approved_by = approver; record.refund_id = refund.refund_id;
    return record;
  });
}

export async function setDraftStatus(draftId: string, status: string) {
  if (backend()) return (await callBackend("POST", "/draft", { op: "decide", draft_id: draftId, status })).record;
  return mutateStore((store) => {
    const draft = (store.drafts || []).find((d: any) => d.draft_id === draftId);
    if (!draft) throw new GateError(`no draft with id '${draftId}'`);
    if (draft.status !== "awaiting human approval")
      throw new GateError(`draft ${draftId} is '${draft.status}', not 'awaiting human approval' - it cannot be decided again`);
    draft.status = status;
    return draft;
  });
}

export async function addDraft(ticketRef: string, draftText: string, revisionOf: string | null) {
  if (backend()) return (await callBackend("POST", "/draft", { op: "revise", ticket_ref: ticketRef, draft_text: draftText, draft_id: revisionOf })).record;
  return mutateStore((store) => {
    store.drafts = store.drafts || [];
    const record = { draft_id: `DRAFT-${String(store.drafts.length + 1).padStart(4, "0")}`,
      ticket_ref: ticketRef, draft_text: draftText, revision_of: revisionOf,
      status: "awaiting human approval" };
    store.drafts.push(record);
    return record;
  });
}

const SETTINGS_CREATE = "CREATE TABLE IF NOT EXISTS support_desk_console_settings (id int PRIMARY KEY, data jsonb NOT NULL)";
const defaults = () => ({ autonomy: {
  refund: { mode: "ask", thresholdUsd: 50 },
  send_reply: { mode: "ask", thresholdUsd: 0 },
  account_change: { mode: "ask", thresholdUsd: 0 } } });
const settingsFile = () => path.join(process.cwd(), ".data", "settings.json");

export async function readSettings(): Promise<any> {
  if (isDemo()) return demoSettings() || defaults();
  if (backend()) return callBackend("GET", "/settings");
  if (!dbUrl()) {
    try { return { ...defaults(), ...JSON.parse(readFileSync(settingsFile(), "utf-8")) }; }
    catch { return defaults(); }
  }
  const client = await getPool().connect();
  try {
    await client.query(SETTINGS_CREATE);
    const r = await client.query("SELECT data FROM support_desk_console_settings WHERE id = 1");
    return r.rows.length ? { ...defaults(), ...r.rows[0].data } : defaults();
  } finally { client.release(); }
}

export async function writeSettings(s: any) {
  if (isDemo()) return setDemoSettings({ ...defaults(), ...s });
  if (backend()) return callBackend("POST", "/settings", s);
  if (!dbUrl()) {
    mkdirSync(path.dirname(settingsFile()), { recursive: true });
    writeFileSync(settingsFile(), JSON.stringify(s, null, 2));
    return s;
  }
  const client = await getPool().connect();
  try {
    await client.query(SETTINGS_CREATE);
    await client.query("INSERT INTO support_desk_console_settings (id, data) VALUES (1, $1::jsonb) ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data", [JSON.stringify(s)]);
    return s;
  } finally { client.release(); }
}
