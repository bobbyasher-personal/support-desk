"""Pure Block Kit builders for the Slack demo surface."""
import json


def _btn(text, action_id, value, style=None):
    b = {"type": "button",
         "text": {"type": "plain_text", "text": text},
         "action_id": action_id, "value": value}
    if style:
        b["style"] = style
    return b


def approval_card(pending, draft, order):
    """Controlled card: fixed layout, values from the record only."""
    payload = json.dumps({"action_id": pending["action_id"],
                          "draft_id": draft["draft_id"],
                          "amount": pending["amount"]})
    return [
        {"type": "header",
         "text": {"type": "plain_text",
                  "text": "Support Desk demo — approval needed"}},
        {"type": "section", "fields": [
            {"type": "mrkdwn",
             "text": f"*Order*\n{pending['order_id']} — {order['item']}"},
            {"type": "mrkdwn",
             "text": f"*Refund (from record)*\n${pending['amount']:.2f}"},
            {"type": "mrkdwn", "text": f"*Pending*\n{pending['action_id']}"},
            {"type": "mrkdwn", "text": "*Gate*\nhuman approval required"},
        ]},
        {"type": "section",
         "text": {"type": "mrkdwn", "text": f"*Draft reply*\n{draft['text']}"}},
        *([{"type": "section",
            "text": {"type": "mrkdwn",
                     "text": f":warning: *{pending['warning']}*"}}]
          if pending.get("warning") else []),
        {"type": "actions", "elements": [
            _btn("Approve refund", "sd_approve", payload, "primary"),
            _btn("Edit draft", "sd_edit", payload),
            _btn("Decline", "sd_decline", payload, "danger"),
        ]},
        {"type": "context", "elements": [
            {"type": "mrkdwn",
             "text": "Demo sandbox — fake tickets, throwaway store. "
                     "The agent proposes, code gates, the human decides."}]},
    ]


def receipt_blocks(record):
    r = record["refund"]
    return [
        {"type": "header",
         "text": {"type": "plain_text", "text": "Receipt — refund issued (demo)"}},
        {"type": "section", "fields": [
            {"type": "mrkdwn", "text": f"*Refund*\n{r['refund_id']}"},
            {"type": "mrkdwn", "text": f"*Amount*\n${r['amount']:.2f}"},
            {"type": "mrkdwn", "text": f"*Order*\n{r['order_id']} → refunded"},
            {"type": "mrkdwn", "text": f"*Approved by*\n{r['approved_by']}"},
        ]},
        {"type": "context", "elements": [
            {"type": "mrkdwn",
             "text": "Read-back receipt from the demo store. "
                     "Approving again will be refused."}]},
    ]


def message_blocks(text):
    return [{"type": "section",
             "text": {"type": "mrkdwn", "text": text}}]


def edit_modal(draft, channel="", ts=""):
    return {
        "type": "modal", "callback_id": "sd_edit_submit",
        "private_metadata": json.dumps(
            {"draft_id": draft["draft_id"], "channel": channel,
             "ts": ts}),
        "title": {"type": "plain_text", "text": "Edit draft (demo)"},
        "submit": {"type": "plain_text", "text": "Save"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [{"type": "input", "block_id": "draft_block",
                    "label": {"type": "plain_text", "text": "Draft reply"},
                    "element": {"type": "plain_text_input",
                                "action_id": "draft_text", "multiline": True,
                                "initial_value": draft["text"]}}],
    }
