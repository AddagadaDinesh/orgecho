# 🧠 OrgEcho

**An AI agent that remembers every decision your organisation has made, and what happened next, so you stop repeating the same mistakes.**

Companies forget. The people who made a decision leave, the post-mortem sits in a forgotten doc, and two years later another department makes the same mistake. OrgEcho is the organisation's institutional memory: before a manager makes a decision, it recalls similar decisions from **any department**, shows what actually happened, and gives a verdict grounded in the company's own history.

**🚀 Live demo:** https://orgecho-l8tmpkwmhlac3rxuleprtp.streamlit.app/~/+/ ([backup link](https://orgecho-l8tmpkwmhlac3rxuleprtp.streamlit.app/?embed=true))

Built with [Hindsight](https://github.com/vectorize-io/hindsight) agent memory by Vectorize.

---

## The problem, in one example

A manager proposes: *"Switch our customer support ticketing tool to a cheaper vendor to cut costs by 30%."*

| Without memory (plain LLM) | With OrgEcho (Hindsight) |
|---|---|
| Generic advice: "Compare features, check reviews, plan a migration." | **RECONSIDER, High risk.** Support already tried this in Sep 2023 (Zendesk → HelpNest): backlog +40%, CSAT 4.4 → 3.6, switched back in 6 months. The same pattern happened in Finance (payroll, travel), Engineering (CI, monitoring) and Operations (fuel cards). Finance now requires a total-cost-of-ownership review for cost-driven vendor switches (Apr 2026). |

The stateless model gives advice anyone could give. OrgEcho gives advice only *this* company could give.

---

## Features

| Feature | What it does | Hindsight API |
|---|---|---|
| 🔍 **Decision Check** | Paste a proposed decision → get similar past decisions, a risk level, a verdict and concrete recommendations. Includes a **Memory ON/OFF** toggle and a side-by-side comparison. | `recall` |
| 💬 **Ask OrgEcho** | Ask open questions across the whole organisation: *"What mistakes do we keep repeating?"* | `reflect` |
| 📝 **Record Outcome** | Log what happened after a decision. It goes straight into memory, so the next check is smarter. | `retain` |
| 📚 **Decision History** | Browse the decision log stored in memory, filtered by department. | – |

---

## How Hindsight memory is used

```
             ┌───────────────────────┐
 decisions → │  retain (ingest.py)   │ ─┐
 outcomes  → │  retain (Record page) │  │
             └───────────────────────┘  ▼
                                 ┌──────────────────────┐
                                 │  Hindsight memory    │
                                 │  bank: one per org   │
                                 │  facts · entities ·  │
                                 │  time · observations │
                                 └──────────────────────┘
                                   │               │
                          recall ◄─┘               └─► reflect
                            │                           │
              Groq LLM writes verdict           answers org-wide
              grounded in recalled evidence     questions directly
```

1. **One memory bank per organisation** (`orgmemory-kestrel`), created with a mission ("stop the organisation from repeating past mistakes") and a skeptical disposition (`skepticism: 4`), so it acts as a cautious advisor.
2. **`retain`** – every decision is stored as a narrative with its real **timestamp**, the department as **context**, the decision ID as **document_id**, and department/result as **metadata** and **tags**. Hindsight extracts facts and entities (departments, owners, vendors) and links them, which is what lets it connect a 2023 Support decision to a 2026 Operations decision.
3. **`recall`** – a new proposal is used as a query. Hindsight runs semantic, keyword, graph and temporal search in parallel and returns the most relevant past decisions and outcomes. These are shown to the user as evidence and passed to the LLM.
4. **`reflect`** – for open questions, Hindsight reasons over the whole bank and returns an answer based on what it retrieved.
5. **Learning loop** – recorded outcomes are retained immediately. Record a new failure and the next Decision Check on a similar proposal cites it.

All memory logic lives in [`orgmemory.py`](orgmemory.py).

---

## Data

`data/decisions.json` holds 41 realistic decision records (2023–2026) for **Kestrel Freight Technologies**, a fictional mid-size logistics software company, across Engineering, Product, Sales, Marketing, Finance, HR, Operations and Customer Support. Each record has a date, owner, decision, rationale, outcome and result.

The data contains recurring organisational patterns of the kind real companies have:

- Cost-driven **vendor switches** that cost more than they saved (payroll, CI, ticketing, travel, monitoring, fuel cards)
- **Big-bang rollouts** that failed vs **phased rollouts / pilots / shadow tests** that succeeded
- **Policy changes without consultation** that caused attrition (office mandate, commission plan)
- **Launches without enablement** (low adoption) vs launches with enablement (high adoption)
- **Deep discounting** that drove churn, later fixed by a discount cap

---

## Run it

**Requirements:** Python 3.10+, a [Hindsight Cloud](https://ui.hindsight.vectorize.io) API key, a free [Groq](https://groq.com) API key.

```bash
git clone https://github.com/AddagadaDinesh/orgecho.git
cd orgecho
pip install -r requirements.txt

cp .env.example .env        # Windows: copy .env.example .env
# open .env and paste your HINDSIGHT_API_KEY and GROQ_API_KEY

python ingest.py            # loads the decision history into Hindsight (run once)
streamlit run app.py        # opens the app in your browser
```

Then try the examples on the Decision Check page: **What past employees faced** and **What new employees should ask**. Turn on **"Show side-by-side"** to see the difference memory makes.

---

## Tech stack

- **Memory:** [Hindsight](https://hindsight.vectorize.io/) (Hindsight Cloud) via `hindsight-client`
- **LLM:** Groq – `openai/gpt-oss-120b` (falls back to `qwen/qwen3-32b`)
- **UI:** Streamlit
- **Language:** Python

## Project structure

```
orgecho/
├── app.py               # Streamlit UI (4 pages)
├── orgmemory.py         # Hindsight retain/recall/reflect + Groq reasoning
├── ingest.py            # loads data/decisions.json into memory
├── data/decisions.json  # 41 decision records
├── requirements.txt
└── .env.example
```

## Learn more about agent memory

- Hindsight on GitHub: https://github.com/vectorize-io/hindsight
- Hindsight docs: https://hindsight.vectorize.io/
- What is agent memory: https://vectorize.io/what-is-agent-memory
