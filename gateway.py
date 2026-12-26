"""Single-process demonstration. The host supplies a trusted role separately."""
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

POLICY = json.loads(Path(__file__).with_name("policy.json").read_text())
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\w)(?:\+?\d[\s().-]*){9,14}\d(?!\w)")


@dataclass(frozen=True)
class Document:
    key: str
    scope: str
    text: str


@dataclass(frozen=True)
class Query:
    question: str
    documents: tuple[str, ...]
    task: str = "lookup"
    output_cap: int = 64
    deadline_ms: int = 5000
    budget_usd: str = "0.01"


class Rejected(ValueError):
    """Reason codes are safe to count. Do not add raw request text."""


def redact(text):
    text, emails = EMAIL.subn("[EMAIL]", text)
    text, phones = PHONE.subn("[PHONE]", text)
    return text, emails + phones


def estimate_tokens(text):
    # A portable workload proxy for the simulation. Providers bill actual tokens.
    return (len(text.encode("utf8")) + 3) // 4


def estimate(tier, inputs, outputs, policy=POLICY):
    cfg = policy["tiers"][tier]
    usd = (Decimal(str(cfg["input_per_million"])) * inputs +
           Decimal(str(cfg["output_per_million"])) * outputs) / 1_000_000
    ms = cfg["startup_ms"] + 1000 * outputs / cfg["tokens_per_second"]
    return usd, ms


class Gateway:
    def __init__(self, documents, policy=POLICY):
        self.policy = policy
        self.docs = {}
        for doc in documents:
            if doc.key in self.docs:
                raise ValueError("duplicate document key")
            self.docs[doc.key] = doc

    def prepare(self, role, request, standard_only=False):
        # 1. Access checks run before assembling context. Reject mixed batches.
        scopes = self.policy["access"].get(role, [])
        keys = request.documents
        if not scopes or not 1 <= len(keys) <= 4 or any(
                k not in self.docs or self.docs[k].scope not in scopes for k in keys):
            raise Rejected("access")
        if not request.question.strip() or request.task not in self.policy["tasks"]:
            raise Rejected("invalid")
        if not 1 <= request.output_cap <= self.policy["max_output"]:
            raise Rejected("capacity")

        # 2. Redact the entire envelope, including authorized context.
        context = "\n".join(self.docs[k].text for k in keys)
        prompt, masked = redact(f"Task: {request.task}\nSources:\n{context}\nQuestion: {request.question}")
        inputs = estimate_tokens(prompt)
        if inputs + request.output_cap > self.policy["max_context"]:
            raise Rejected("capacity")

        # 3. Route by task and prompt size, then check worst-case constraints.
        complex_task = (request.task in self.policy["complex_tasks"] or
                        inputs > self.policy["compact_max_input"])
        tier = "standard" if standard_only or complex_task else "compact"
        cost, latency = estimate(tier, inputs, request.output_cap, self.policy)
        budget = Decimal(request.budget_usd)
        if not budget.is_finite() or budget < cost:
            raise Rejected("budget")
        if request.deadline_ms < latency:
            raise Rejected("deadline")
        audit = {"tier": tier, "input_estimate": inputs, "output_cap": request.output_cap,
                 "redactions": masked, "estimated_max_usd": float(cost),
                 "modeled_ms": round(latency, 2)}
        return prompt, audit

    def handle(self, role, request, provider):
        prompt, audit = self.prepare(role, request)
        answer = provider(audit["tier"], prompt, request.output_cap)
        # 4. Check the result and return only aggregate metadata for logging.
        if not isinstance(answer, str) or not answer.strip():
            raise Rejected("empty_output")
        if estimate_tokens(answer) > request.output_cap:
            raise Rejected("output_limit")
        clean, hits = redact(answer)
        audit["output_redactions"] = hits
        return clean, audit


CATALOG = [
    Document("delivery", "public", "Standard delivery takes 3 days. Express delivery takes 1 day."),
    Document("returns", "public", "Unopened orders have a 14-day return window."),
    Document("cases", "support", "Escalate damaged parcels to help@example.org within 24 hours."),
    Document("payout", "finance", "Reconcile payouts on Friday. Owner line +1 202 555 0134."),
]


if __name__ == "__main__":
    query = Query("Draft an escalation reply for alex@example.org.", ("cases",))
    demo = Gateway(CATALOG)

    def preview(tier, prompt, cap):
        print("Sanitized provider input\n" + prompt)
        return "Escalate damaged parcels within 24 hours."

    print(demo.handle("support", query, preview))
