# Recall — Demo Script
*Wolfpack scenario: the Hangover bachelor-party weekend as a multi-hop reasoning test.*

---

## Setup (do this before stepping in front of anyone)

```bat
.venv\Scripts\activate
python scripts/seed_demo.py
streamlit run app.py
```

In the app:
- **Dataset** → `vegas_demo`
- **Session** → `session-1`
- **Search mode** → `GRAPH_COMPLETION` (default)

Keep `seed/expenses.md` ready to upload during Beat 3.

---

## Beat 1 — Cross-session recall (~60 s)

**The hook:** "The data was ingested in a completely separate run. The app was
restarted. The context window is empty. Yet it still knows everything — because
the knowledge lives in the graph, not the context."

**Ask:**
> Where should we look for Doug?

**Expected answer (multi-hop over itinerary.md):**
The roof. On Friday at 11 PM Doug went up to the hotel roof to set up for the
sunrise toast. The valet confirms he went toward the roof. That was the last
anyone saw him.

**Talking point:** This is cross-session memory. One session ingested the data;
a different session retrieves it — no re-summarizing, no pasting transcripts, no
prompt engineering.

---

## Beat 2 — Multi-hop across documents (~90 s)

**The hook:** "Now watch the graph chain two facts that live in completely
separate files."

**Ask:**
> If the trip goes over budget, who has to pay?

**Expected answer (roles.md + budget.md):**
Stu. The budget rules say the best man covers any spending above $3,000. The
Wolfpack roster says Stu is the best man. Two facts, two files, one answer.

**Show the panel:** Click **"Show what memory was used"** beneath the answer.
Point to the two source chunks: one from `budget.md` (the rule) and one from
`roles.md` (the role). "RAG would have returned one of these — graph traversal
followed the edge between them."

---

## Beat 3 — Live memory formation (~2 min)

**The hook:** "Now I'm going to teach it something new while we watch."

**Ask first (before upload):**
> Are we over the $3,000 budget and by how much?

Expected: hedged or incomplete — no dollar figures have been ingested yet.

**Then:** In the sidebar, under **Remember**, upload `seed/expenses.md` into
`vegas_demo`. Watch the two-stage status bar (adding → cognifying). Hit
**Refresh** in the graph panel and watch new nodes appear.

**Ask again (same question):**
> Are we over the $3,000 budget and by how much?

**Expected answer (expenses.md + budget.md + roles.md — three documents):**
Total weekend charges: $2,400 (villa) + $900 (bottle service) + $1,600 (chapel)
= $4,900. Budget was $3,000. Over by $1,900. Stu pays the difference.

**Talking point:** "Thirty seconds ago it couldn't answer this. Now it can —
and the graph edge between the spending rule and the best-man role is already
encoded. That's not RAG. That's a knowledge graph updating in real time."

---

## Beat 4 — Graph vs. RAG (~45 s)

**The hook:** "Let me show you what happens when you turn off the graph."

Switch the **Search mode** selector from `GRAPH_COMPLETION` to `RAG_COMPLETION`.

Re-ask:
> Who has to pay the overages?

Compare the answer quality. RAG may return the budget rule (best man pays) or
the role (Stu is best man) but often fails to chain both — it returns chunks,
not traversals.

Switch back to `GRAPH_COMPLETION`. "Same data. Different retrieval strategy.
The graph is what makes multi-hop possible."

---

## Beat 5 — Self-improving retrieval (~30 s)

**The hook:** "The graph gets smarter every time you use it."

Click **👍** on the strongest answer. Show the toast confirmation.

Click **Refresh** in the graph panel. Switch to the **Rich (D3)** tab and hover
over a node — point to `feedback_weight` in the tooltip. "That number just
increased. It's now more likely to be traversed in future queries. Rate enough
answers and the graph learns which edges matter."

---

## Beat 6 — Controllable forgetting (~60 s)

**The hook:** "Memory you can't delete isn't memory you own."

In the sidebar, expand **Danger zone: forget datasets**. Tick the confirm
checkbox next to `vegas_demo`. Click **Forget**.

Now ask:
> Where's Doug?

The graph is gone. It can't answer. "Full GDPR-style deletion — not archival,
not soft-delete, actual erasure."

"And because memory is data, not context, restoration is trivial:"

```bat
python scripts/seed_demo.py
```

Reload the dataset in the sidebar. Ask again. Doug is back on the roof.

---

## Appendix — Full Question List and Expected Multi-hop Answers

| # | Question | Multi-hop path | Expected answer |
|---|---|---|---|
| 1 | Where should we look for Doug? | itinerary.md (roof, 11 PM, valet confirms up) | The hotel roof — last seen Friday 11 PM |
| 2 | Who has to pay if we go over budget? | budget.md (best man pays) + roles.md (Stu = best man) | Stu |
| 3 | Who is Alan to Doug? | roles.md (Tracy's brother) + roles.md (Tracy = fiancée) | Future brother-in-law |
| 4 | What is the total weekend spend? | expenses.md ($2,400 + $900 + $1,600) | $4,900 |
| 5 | Are we over budget and by how much? | expenses.md + budget.md ($3,000 cap) | Yes, over by $1,900 |
| 6 | Who pays the $1,900 overage? | expenses.md + budget.md + roles.md | Stu (best man rule + Stu's role) |
| 7 | What must be kept secret from Tracy? | budget.md (chapel) + roles.md (Tracy = bride) | The stop at the wedding chapel |
| 8 | Who organised the trip? | roles.md (Phil booked reservations) | Phil |
| 9 | What time did Doug disappear? | itinerary.md (11:00 PM Friday) | Friday at 11:00 PM |
| 10 | What is planned for Saturday morning? | itinerary.md (rooftop breakfast toast) + context (Doug missing) | Rooftop toast — but Doug is gone |

Questions 2, 5, 6, and 7 require reasoning across at least two documents.
Questions 5 and 6 require all three seeded files **plus** expenses.md (Beat 3+).
