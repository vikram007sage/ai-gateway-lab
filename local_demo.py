"""Optional loopback-only adapter. Both profiles share one model in this smoke test."""
import json
from urllib.request import Request, urlopen

from gateway import CATALOG, Gateway, Query, Rejected


def complete(tier, prompt, cap):
    payload = {"model": "smollm2", "temperature": 0, "seed": 42, "max_tokens": min(32, cap),
               "messages": [{"role": "system", "content": "Answer briefly using only the sources."},
                            {"role": "user", "content": prompt}]}
    req = Request("http://127.0.0.1:18765/v1/chat/completions",
                  json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)["choices"][0]["message"]["content"]


if __name__ == "__main__":
    router = Gateway(CATALOG)
    for role, request in [
        ("visitor", Query("What is the return window?", ("returns",))),
        ("support", Query("Compare delivery options for alex@example.org.", ("delivery",), "compare", output_cap=128)),
        ("visitor", Query("When do we pay?", ("payout",))),
    ]:
        try:
            answer, audit = router.handle(role, request, complete)
            print(audit, answer)
        except Rejected as exc:
            print("Rejected:", str(exc))
