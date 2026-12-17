"""OrgEcho core: Hindsight memory + Groq LLM.

Hindsight does the remembering (retain / recall / reflect).
Groq does the fast reasoning on top of what Hindsight recalls.
"""
import json
import os
from datetime import datetime

from dotenv import load_dotenv
from hindsight_client import Hindsight
from openai import OpenAI

load_dotenv()

BANK_ID = os.getenv("HINDSIGHT_BANK_ID", "orgmemory-kestrel")
COMPANY = "Kestrel Freight Technologies"
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

BANK_MISSION = (
    f"You are the institutional memory of {COMPANY}, a logistics software company. "
    "You remember every major decision made by any department, why it was made, "
    "and what actually happened afterwards. Your job is to stop the organisation "
    "from repeating past mistakes and to reuse what worked."
)


def get_hindsight() -> Hindsight:
    return Hindsight(
        base_url=os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io"),
        api_key=os.getenv("HINDSIGHT_API_KEY"),
        timeout=120.0,
    )


def get_llm() -> OpenAI:
    # Groq exposes an OpenAI-compatible API
    return OpenAI(api_key=os.getenv("GROQ_API_KEY"), base_url="https://api.groq.com/openai/v1")


def ensure_bank(hs: Hindsight) -> None:
    """Create the memory bank. A cautious, evidence-driven advisor."""
    try:
        hs.create_bank(
            bank_id=BANK_ID,
            name="OrgMemory - Kestrel Freight",
            mission=BANK_MISSION,
            disposition={"skepticism": 4, "literalism": 3, "empathy": 2},
        )
    except Exception as e:  # bank already exists, or create is idempotent
        print(f"(bank setup note: {e.__class__.__name__})")


def decision_to_text(d: dict) -> str:
    """Turn a decision record into a narrative Hindsight can extract facts from."""
    return (
        f"On {d['date']}, the {d['department']} department at {COMPANY} decided: {d['decision']} "
        f"Decision owner: {d['owner']}. Reason given: {d['rationale']} "
        f"What happened afterwards: {d['outcome']} "
        f"Overall result of this decision: {d['result'].upper()}."
    )


def retain_decision(hs: Hindsight, d: dict) -> None:
    hs.retain(
        bank_id=BANK_ID,
        content=decision_to_text(d),
        timestamp=datetime.fromisoformat(d["date"]),
        context=f"{d['department']} department decision log",
        document_id=d["id"],
        metadata={"department": d["department"], "result": d["result"], "owner": d["owner"]},
        tags=[d["department"].lower().replace(" ", "-"), d["result"]],
    )


def recall_precedents(hs: Hindsight, proposal: str, max_items: int = 8) -> list:
    """Find past decisions and outcomes related to a new proposal."""
    resp = hs.recall(
        bank_id=BANK_ID,
        query=f"Past decisions, outcomes and lessons similar to: {proposal}",
        max_tokens=3000,
        budget="mid",
    )
    out = []
    for r in resp.results[:max_items]:
        out.append({
            "text": r.text,
            "when": (r.occurred_start or r.mentioned_at or "")[:10],
            "type": r.type or "",
            "source": r.document_id or "",
        })
    return out


VERDICT_FORMAT = """Answer in this exact markdown format:

### Verdict: <PROCEED / PROCEED WITH CHANGES / RECONSIDER>
**Risk level:** <Low / Medium / High>

**Why:** <2-3 sentences>

**Similar past decisions:**
- <date, department: what was decided -> what happened>

**Recommendation:**
1. <specific action>
2. <specific action>
3. <specific action>
"""


def check_decision_without_memory(llm: OpenAI, proposal: str) -> str:
    """BEFORE: a normal stateless LLM with no organisational memory."""
    msg = [
        {"role": "system", "content": f"You are a management advisor at {COMPANY}. "
         "You have NO access to this company's history or past decisions. "
         "In the 'Similar past decisions' section write exactly: '- No company history available.' "
         "Never invent past decisions. " + VERDICT_FORMAT},
        {"role": "user", "content": f"Proposed decision: {proposal}"},
    ]
    r = get_completion(llm, msg)
    return r


def check_decision_with_memory(llm: OpenAI, proposal: str, precedents: list) -> str:
    """AFTER: the same LLM, grounded in what Hindsight recalled."""
    evidence = "\n".join(f"- [{p['when']}] {p['text']}" for p in precedents) or "- (no related memories)"
    msg = [
        {"role": "system", "content": (
            f"You are OrgEcho, the institutional memory of {COMPANY}. "
            "You must base your answer on the organisation's own past decisions listed below. "
            "Point out repeated patterns across departments. Cite dates and departments. "
            "Never invent past decisions that are not in the evidence.\n\n" + VERDICT_FORMAT)},
        {"role": "user", "content": f"Organisation memory (recalled by Hindsight):\n{evidence}\n\nProposed decision: {proposal}"},
    ]
    return get_completion(llm, msg)


def get_completion(llm: OpenAI, messages: list) -> str:
    try:
        r = llm.chat.completions.create(model=GROQ_MODEL, messages=messages, temperature=0.3)
        return r.choices[0].message.content
    except Exception as e:
        # Fallback model if the primary one errors or is rate-limited
        r = llm.chat.completions.create(model="qwen/qwen3-32b", messages=messages, temperature=0.3)
        text = r.choices[0].message.content
        if "</think>" in text:
            text = text.split("</think>", 1)[1].strip()
        return text


def ask_org(hs: Hindsight, question: str) -> str:
    """Hindsight reflect: reasons over the whole memory bank to answer a question."""
    resp = hs.reflect(
        bank_id=BANK_ID,
        query=question,
        budget="mid",
        context=f"A manager at {COMPANY} is asking the organisational memory.",
    )
    return resp.text


NEW_JOINEE_DECISIONS_PATH = "data/new_joinee_decisions.json"
RECORDED_DECISIONS_PATH = "data/recorded_decisions.json"


def record_outcome(hs: Hindsight, department: str, owner: str, decision: str,
                   rationale: str, outcome: str, result: str, date: str) -> str:
    """Learning loop: new outcomes go straight back into memory."""
    d = {
        "id": f"DEC-NEW-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "date": date, "department": department, "owner": owner,
        "decision": decision, "rationale": rationale, "outcome": outcome, "result": result,
    }
    retain_decision(hs, d)

    os.makedirs(os.path.dirname(RECORDED_DECISIONS_PATH) or ".", exist_ok=True)
    if os.path.exists(RECORDED_DECISIONS_PATH):
        with open(RECORDED_DECISIONS_PATH, encoding="utf-8") as f:
            recorded = json.load(f)
    else:
        recorded = []
    recorded.append({**d, "source": "recorded"})
    with open(RECORDED_DECISIONS_PATH, "w", encoding="utf-8") as f:
        json.dump(recorded, f, indent=2)

    return d["id"]


def load_decisions(path: str = "data/decisions.json") -> list:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_all_decisions(
    decisions_path: str = "data/decisions.json",
    new_joinee_path: str = NEW_JOINEE_DECISIONS_PATH,
    recorded_path: str = RECORDED_DECISIONS_PATH,
) -> list:
    """Return seeded, new-joinee, and recorded decisions combined, sorted by date."""
    decisions = []
    for path in (decisions_path, new_joinee_path, recorded_path):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                decisions.extend(json.load(f))
    return sorted(decisions, key=lambda d: d.get("date", ""))
