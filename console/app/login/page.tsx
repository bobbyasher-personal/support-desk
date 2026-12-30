"use client";
import { useState } from "react";
export default function Login() {
  const [pw, setPw] = useState(""); const [err, setErr] = useState("");
  async function submit(e: any) {
    e.preventDefault();
    const r = await fetch("/api/login", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: pw }) });
    if (r.ok) window.location.href = "/";
    else setErr("Wrong password.");
  }
  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center",
      background: "#0b0e14", color: "#e6e6e6", fontFamily: "system-ui" }}>
      <form onSubmit={submit} style={{ display: "grid", gap: 12, width: 300 }}>
        <h1 style={{ fontSize: 20, margin: 0 }}>Support Desk console</h1>
        <p style={{ margin: 0, opacity: 0.7, fontSize: 14 }}>Operator sign-in.</p>
        <input type="password" value={pw} onChange={e => setPw(e.target.value)}
          placeholder="Password" autoFocus
          style={{ padding: 10, borderRadius: 8, border: "1px solid #333",
            background: "#12161f", color: "#e6e6e6" }} />
        {err && <p style={{ margin: 0, color: "#ff7b72", fontSize: 14 }}>{err}</p>}
        <button style={{ padding: 10, borderRadius: 8, border: 0,
          background: "#2f81f7", color: "white", cursor: "pointer" }}>Sign in</button>
      </form>
    </main>
  );
}
