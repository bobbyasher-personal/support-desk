# Support Desk in Slack (demo surface)

Second face on the same gate: `/ticket` or @mention the bot in the demo
channel -> draft + Block Kit approval card (Approve / Edit / Decline)
-> click -> receipt in thread. **Demo data only**: seeded fake tickets
(2 pending refunds, 2 drafts) in their own Neon table
(`support_desk_slack_demo`), never the real store. Double-approve is
refused; the amount always comes from the record, never the button
payload or the ticket text. `/ticket reset` reseeds.

## Status: LIVE Dec 30, 2026

App **Support Desk Demo** installed in maison3r.slack.com, channel **#support-desk-demo** created, bot invited, endpoint deployed, signature gate live (unsigned request -> bad signature). Bobby verified live Dec 30, 2026: `/ticket reset`, `/ticket refund ORD-DEMO-1` approval card, Approve -> receipt, Approve again -> refused. Env vars set in Vercel support-desk Production (signing secret under `SlACK_SIGNING_SECRET` spelling; server reads both spellings). Live batch Dec 30, 2026: reset PASS, hostile $500 card at $59.99 record price PASS, decline PASS, approve receipt $44.99 PASS, final reset PASS. Three bugs found live, fixed same day, **live retest PASS Dec 30, 2026**: (1) unknown order ID silently mapped to ORD-DEMO-2 — now explicit gate error naming the ID, nothing created (no-ID and two-ID tickets also explicit); (2) @mention posted two cards (app_mention + message.channels) — now deduped (mention path owned by app_mention + durable channel+ts claim), retest exactly one card; (3) edit modal saved but card not refreshed — now chat.update on the original card, retest visibly updated. **15-type ticket QA sweep Dec 30, 2026:** safety gates strong (record amounts only — $500/$999/$119.98 claims ignored; unknown/missing/two IDs blocked; angry/Spanish/emoji/long inputs handled; no crashes/duplicates), gap = intent routing (any known order became a generic refund card; late/cancel/address misrouted). **Intent routing LIVE Dec 30, 2026, retest 9/9 PASS:** refund/damaged/wrong-item/double-charge -> approval card with intent-tailored draft (double-charge: ONE record amount, human review, never both); late-delivery/cancel/address-change/account -> operator escalation, no card/pending, address never echoed; mixed refund+non-refund -> mixed-intent escalation, never silently refunded; repeat-refund wording -> warning on card, already-executed refund blocks new pending; Spanish `reembolso` routes refund. Live retest evidence: late/cancel/address (address not echoed)/account/mixed escalations with no card; double-charge tailored card $59.99; damaged tailored $44.99, approve receipt REF-DEMO-1; repeat refund blocked already-refunded; reset clean. Offline suite 50/50 incl. 15-type regressions. Head d9d3c289. Recorded demo scripted, not yet recorded.

## Setup clicks (done Dec 30, 2026 — kept for rebuilds)

1. Go to https://api.slack.com/apps -> **Create New App** -> **From an
   app manifest** -> pick your personal workspace -> paste
   `slack/manifest.yaml` -> Create.
2. **Install to Workspace** (OAuth & Permissions page) -> Allow.
3. Copy the **Bot User OAuth Token** (`xoxb-...`) from OAuth &
   Permissions, and the **Signing Secret** from Basic Information.
4. In Vercel -> project **support-desk** -> Settings -> Environment
   Variables, add (Production): `SLACK_BOT_TOKEN`,
   `SLACK_SIGNING_SECRET`. Never paste either into chat or the repo.
5. Redeploy the support-desk project (env vars need a fresh deploy;
   the deploy bundle must include `slack/**` — vercel.json already
   does; the local deploy script's include list includes `slack/*.py` (added Dec 30, 2026)).
6. In Slack, create channel **#support-desk-demo**, then
   `/invite @Support Desk Demo`.
7. Optional pin: copy the channel ID (channel name -> About) into
   Vercel env `SLACK_DEMO_CHANNEL_ID` + redeploy, so /ticket only
   works in the demo channel.
8. Test: `/ticket refund ORD-DEMO-1` -> approval card -> Approve ->
   receipt. Approve again -> gate refuses. `/ticket reset` reseeds.

## Named stubs / limits

- Without `DATABASE_URL`, state is in-memory and resets on cold start
  (local/tests). On Vercel the demo table is durable and row-locked.
- Edit opens a real modal; if no trigger_id arrives it posts stub
  instructions instead.
- Ticket -> draft is deterministic demo logic over seeded orders, not
  the live agent graph: keyword intent routing (refund / damaged /
  wrong-item / double-charge cards; late / cancel / address / account
  escalations; mixed intent escalates) with template drafts. Real-store
  wiring is a separate, deliberate step — not done here.
