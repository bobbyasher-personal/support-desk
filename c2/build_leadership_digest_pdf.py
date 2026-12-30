#!/usr/bin/env python3
"""Render LEADERSHIP_DIGEST.pdf (shareable, print-friendly, light theme).

Mirrors LEADERSHIP_DIGEST.md. Run with the docs venv:
  ~/workspace/agent-engineering/.venv-docs/bin/python build_leadership_digest_pdf.py
"""
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (HRFlowable, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

OUT = Path(__file__).with_name("LEADERSHIP_DIGEST.pdf")
INK = HexColor("#1a1a2e")
ACCENT = HexColor("#0f4c81")
MUTED = HexColor("#555566")
RULE = HexColor("#c9ccd6")
LIGHT = HexColor("#edf3f8")

S = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=21,
                            leading=25, textColor=INK, spaceAfter=2),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=11.5,
                               leading=15, textColor=ACCENT, spaceAfter=8),
    "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12.5,
                        leading=15, textColor=INK, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10,
                           leading=13.5, textColor=INK, alignment=TA_LEFT,
                           spaceAfter=5),
    "item": ParagraphStyle("item", fontName="Helvetica", fontSize=9.8,
                           leading=13, textColor=INK, leftIndent=14,
                           bulletIndent=2, spaceAfter=2),
    "thesis": ParagraphStyle("thesis", fontName="Helvetica-Bold", fontSize=12,
                             leading=16, textColor=ACCENT, spaceAfter=6),
    "small": ParagraphStyle("small", fontName="Helvetica-Oblique", fontSize=9.5,
                            leading=13, textColor=MUTED, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="Helvetica-Bold", fontSize=13,
                           leading=16, textColor=ACCENT, alignment=1),
    "cellsub": ParagraphStyle("cellsub", fontName="Helvetica", fontSize=8.2,
                              leading=10, textColor=MUTED, alignment=1),
}


def P(text, style="body"):
    return Paragraph(text, S[style])


def bullet(text):
    return Paragraph(text, S["item"], bulletText="•")


story = [
    P("Support Desk: 23 sessions, one real product", "title"),
    P("An agent-engineering curriculum for leaders, learned by building — "
      "not by watching slides.", "subtitle"),
    HRFlowable(width="100%", thickness=1, color=RULE, spaceAfter=8),
    P("[90-second demo video]", "small"),
    P("What was built", "h"),
    P("Over 23 build-first sessions, one product grew piece by piece: "
      "<b>Support Desk</b>, a system that takes a customer support ticket to "
      "a resolved, human-approved reply. It reads the ticket, checks policy "
      "documents and cites them, drafts the reply, and prepares actions like "
      "refunds — but a person approves every send and every refund. It runs "
      "today on four surfaces: an operator console, a public demo, a Slack "
      "channel, and a locked-down plug other agents can call."),
    P("Most agent courses end at a demo. This one ended at a finished, "
      "tested product, because every session added one real piece of the "
      "same system."),
    P("The thesis", "h"),
    P("The agent proposes. Code gates. The human decides. The receipt "
      "proves it.", "thesis"),
    P("Rules that must never break live in ordinary code, not in instructions "
      "to the model — instructions are suggestions; code is a wall. A hostile "
      "ticket demanding a $500 refund with “no approval needed” gets an "
      "approval card at the real record price, $59.99. Clicking Approve "
      "twice executes once and refuses the second time, on camera."),
    P("The proof", "h"),
]

proof = Table(
    [[P("33/33", "cell"), P("20/20", "cell"), P("92/100", "cell"),
      P("0", "cell"), P("9/9", "cell")],
     [P("exam, 3 runs each", "cellsub"), P("unseen tickets", "cellsub"),
      P("hardening rubric", "cellsub"), P("refunds before approval, ever",
                                          "cellsub"),
      P("live Slack QA", "cellsub")]],
    colWidths=[1.42 * inch] * 5)
proof.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
    ("BOX", (0, 0), (-1, -1), 0.6, RULE),
    ("INNERGRID", (0, 0), (-1, -1), 0.4, RULE),
    ("TOPPADDING", (0, 0), (-1, -1), 6),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
]))
story += [
    proof, Spacer(1, 6),
    bullet("<b>33/33</b> on the product's own exam, run three times each — "
           "it must pass every time, not most times."),
    bullet("<b>20/20</b> on unseen tickets the system had never been "
           "tested on."),
    bullet("<b>92/100</b> on a hardening rubric published <i>before</i> the "
           "failure drills ran — so the score couldn't be rationalized "
           "afterward."),
    bullet("<b>Zero refunds before approval. Ever.</b> Across every test, "
           "drill, and attack."),
    bullet("<b>9/9</b> live Slack QA: late, cancel, address-change, and "
           "password tickets escalate to a human instead of being "
           "auto-refunded; repeat refunds are blocked."),
    P('Try it: <link href="https://support-desk-demo-bobbyasher-personals-'
      'projects.vercel.app" color="#0f4c81">live demo</link> · Code: '
      '<link href="https://github.com/bobbyasher-personal/support-desk" '
      'color="#0f4c81">github.com/bobbyasher-personal/support-desk</link>'),
    P("Seven skills, one line each", "h"),
    bullet("<b>1. System design</b> — a fixed spine with gates; the agent "
           "supplies judgment only where judgment is needed."),
    bullet("<b>2. Tool design</b> — few, well-shaped tools beat many raw "
           "ones; other agents use the same tools unchanged."),
    bullet("<b>3. Retrieval</b> — answers come from documents with checked "
           "citations, not from the model's memory."),
    bullet("<b>4. Reliability</b> — killed mid-run, duplicated, attacked, "
           "spiked 3×: the drills pass, three real bugs found and fixed."),
    bullet("<b>5. Security</b> — the agent acts with the user's permissions, "
           "never a master key; approvals and receipts on every write."),
    bullet("<b>6. Evaluation</b> — the exam decides what ships, including "
           "rejecting the system's own self-improvement proposals."),
    bullet("<b>7. Product thinking</b> — the approval line was designed "
           "before any code; cost per resolved ticket is measured, not "
           "guessed."),
    P("Honest stubs", "h"),
    P("Demo ticket handling in Slack is simplified logic, not the full "
      "agent; a cheaper-model swap and one safety monitor are proven in "
      "simulation, pending the switch below; no real customer yet — that's "
      "the next milestone, not a launch claim."),
    P("What's next", "h"),
    P("Switch the underlying model (the exam must still pass 33/33, or the "
      "switch doesn't ship), add a voice front door over the same gated "
      "pipeline, then grow it into a real platform: real ticket intake, "
      "operator accounts, per-document permissions, one real customer."),
    Spacer(1, 4),
    P("Built in public, one session at a time. The commit history is the "
      "course diary.", "small"),
]

SimpleDocTemplate(str(OUT), pagesize=LETTER,
                  leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                  topMargin=0.65 * inch, bottomMargin=0.65 * inch,
                  title="Support Desk — Leadership Digest",
                  author="Bobby Asher").build(story)
print(OUT, OUT.stat().st_size, "bytes")
