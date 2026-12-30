"use client";
import { useEffect, useState, useCallback } from "react";

type Any = any;
export default function Console() {
  const [state, setState] = useState<Any>(null);
  const [steps, setSteps] = useState<{ label: string; done: boolean }[]>([]);
  const [paused, setPaused] = useState(false);
  const [ignored, setIgnored] = useState<string[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  const [dial, setDial] = useState<Any>(null);

  const load = useCallback(async () => {
    const s = await (await fetch("/api/state")).json();
    setState(s); setDial(s.settings.autonomy);
  }, []);
  useEffect(() => { load(); }, [load]);

  useEffect(() => { // AG-UI-shaped step stream (replay stub, see /api/events)
    if (paused) return;
    const es = new EventSource("/api/events");
    es.onmessage = (e) => {
      const ev = JSON.parse(e.data);
      if (ev.type === "STEP_STARTED") setSteps(p => [...p, { label: ev.label, done: false }]);
      if (ev.type === "STEP_FINISHED") setSteps(p => p.map(s => s.label === ev.label ? { ...s, done: true } : s));
      if (ev.type === "RUN_FINISHED") es.close();
    };
    es.onerror = () => es.close();
    return () => es.close();
  }, [paused]);

  async function act(url: string, body: object, ok: string) {
    const r = await (await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();
    setMsg(r.ok ? ok : `Gate refused: ${r.error}`);
    await load();
  }
  if (!state) return <main><h1>Support Desk — Operator Console</h1><p className="muted">Loading…</p></main>;
  const inbox = [
    ...state.pending.map((a: Any) => ({ kind: "refund", id: a.action_id, a })),
    ...state.drafts.map((d: Any) => ({ kind: "draft", id: d.draft_id, d })),
  ].filter((i: Any) => !ignored.includes(i.id));

  return <main>
    <h1>Support Desk — {state.demo ? "Demo Sandbox" : "Operator Console"}</h1>
    {state.demo && <div className="card" role="status"><strong>DEMO — fake data.</strong> Full interaction: edit drafts, approve refunds, watch receipts land. Nothing here touches the real store. <button onClick={async () => { await fetch("/api/reset", { method: "POST" }); setIgnored([]); setMsg("Demo reset to seed data."); await load(); }}>Reset demo</button></div>}
    <p className="muted">The agent prepares; you decide. Nothing sends or refunds without your click — the gate is in code, this surface only carries the click.</p>
    {msg && <div className="card" role="status">{msg}</div>}
    <div className="grid">
      <section>
        <div className="card"><h2>What the agent is doing</h2>
          {steps.length === 0 && <p className="muted">No steps yet.</p>}
          {steps.map((s, i) => <div key={i} className={"step" + (s.done ? " done" : "")}>{s.done ? "✓ " : "… "}{s.label}</div>)}
          <div className="row" style={{ marginTop: 12 }}>
            <button onClick={() => { setSteps([]); setPaused(p => !p); }}>{paused ? "Resume stream" : "Pause stream"}</button>
            <button disabled title="Named stub: backend has no mid-run steering yet">Redirect agent (stub)</button>
          </div>
          <p className="muted">Step stream is a plain-language replay from store state (AG-UI-shaped events). Live CopilotKit streaming is the named swap point — see console README.</p>
        </div>
        <div className="card"><h2>Policy citations</h2>
          {state.articles.map((a: Any) => <span key={a.id} className="chip" title={a.body}>📎 {a.title}</span>)}
        </div>
        <div className="card"><h2>Receipts</h2>
          {state.refunds.length === 0 && <p className="muted">No refunds issued yet.</p>}
          <table><tbody>{state.refunds.map((r: Any) => <tr key={r.refund_id}>
            <td>{r.refund_id}</td><td>{r.order_id}</td><td>${Number(r.amount).toFixed(2)}</td>
            <td>approved by {r.approved_by}</td><td>{r.status}</td></tr>)}</tbody></table>
          {state.executed.map((a: Any) => <p key={a.action_id} className="muted">{a.action_id}: {a.type} {a.order_id} — {a.status}{a.refund_id ? ` (${a.refund_id})` : ""}</p>)}
        </div>
        <div className="card"><h2>Autonomy dial</h2>
          {dial && Object.entries(dial).map(([k, v]: Any) => <div key={k} className="row" style={{ marginBottom: 8 }}>
            <span style={{ minWidth: 130 }}>{k.replace("_", " ")}</span>
            <select value={v.mode} onChange={e => setDial({ ...dial, [k]: { ...v, mode: e.target.value } })}>
              <option value="ask">Always ask me</option><option value="auto_under">Auto-approve under threshold</option>
            </select>
            <span>$</span><input type="number" style={{ width: 80 }} value={v.thresholdUsd}
              onChange={e => setDial({ ...dial, [k]: { ...v, thresholdUsd: Number(e.target.value) } })} />
          </div>)}
          <button onClick={async () => { await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ autonomy: dial }) }); setMsg("Autonomy dial saved. Note: auto-approve enforcement is not wired yet — the gate still asks for every action."); }}>Save dial</button>
          <p className="muted">Stored as settings. Enforcement is a named stub: until it passes the eval gate, every refund/send still waits for your click.</p>
        </div>
      </section>
      <section>
        <div className="card"><h2>Agent Inbox — decisions waiting ({inbox.length})</h2>
          {inbox.length === 0 && <p className="muted">Nothing waiting. The agent surfaces only decisions here.</p>}
          {inbox.map((i: Any) => i.kind === "refund" ? (
            /* CONTROLLED approval card: fixed layout, agent fills values only */
            <div key={i.id} className="card approval">
              <div className="muted">REFUND APPROVAL · {i.a.action_id}</div>
              <div className="amount">${Number(i.a.amount).toFixed(2)}</div>
              <table><tbody>
                <tr><td>Order</td><td>{i.a.order_id} — {i.a.item}</td></tr>
                <tr><td>Reason</td><td>{i.a.reason}</td></tr>
                <tr><td>If you approve</td><td>Refund is issued immediately and the order is marked refunded. A receipt is written.</td></tr>
                <tr><td>If you decline</td><td>Nothing moves. The ticket returns to the agent for another approach.</td></tr>
              </tbody></table>
              <div className="row" style={{ marginTop: 12 }}>
                <button className="primary" onClick={() => act("/api/approve", { action_id: i.id, approver: "operator" }, `Approved — refund issued for ${i.a.order_id}. Receipt below.`)}>Approve refund</button>
                <button onClick={() => setIgnored([...ignored, i.id])}>Ignore for now</button>
              </div>
            </div>) : (
            <div key={i.id} className="card">
              <div className="muted">DRAFT REPLY · {i.d.draft_id} · ticket {i.d.ticket_ref}</div>
              <textarea value={edits[i.id] ?? i.d.draft_text}
                onChange={e => setEdits({ ...edits, [i.id]: e.target.value })} />
              <div className="row" style={{ marginTop: 10 }}>
                <button className="primary" onClick={() => act("/api/draft", { op: "decide", draft_id: i.id, status: "approved" }, "Draft approved.")}>Accept &amp; approve</button>
                <button disabled={!edits[i.id] || edits[i.id] === i.d.draft_text}
                  onClick={() => act("/api/draft", { op: "revise", draft_id: i.id, ticket_ref: i.d.ticket_ref, draft_text: edits[i.id] }, "Edited version saved as a new draft revision.")}>Save edit as revision</button>
                <button onClick={() => act("/api/draft", { op: "decide", draft_id: i.id, status: "declined" }, "Draft declined.")}>Respond: decline</button>
                <button onClick={() => setIgnored([...ignored, i.id])}>Ignore</button>
              </div>
            </div>))}
        </div>
      </section>
    </div>
  </main>;
}
