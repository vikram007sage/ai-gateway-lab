# AI gateway lab

**How much does task-aware routing save after enforcing access, budget and latency constraints?** This independent prototype explores an enterprise AI gateway use case inspired by the TrueFoundry GenAI ProdEdge product challenge. It runs locally with a fictional retailer, synthetic traffic and a replaceable model adapter.

**At a 40% complex workload mix**, routing lowered modeled cost by **42.15%** on the 432 requests both policies accepted. It also accepted 112 more requests under the same budgets and deadlines. The estimates assume a compact model can handle simple tasks. Answer quality and actual provider bills need a separate trial.

Open [report.html](report.html) locally after cloning to change the workload mix. [Raw results](results.json) include all 11 scenarios.

## Decision table

| 1,000 requests, seed 42 | Standard only | Task-aware |
| --- | ---: | ---: |
| Access denied before retrieval | 357 | 357 |
| Estimated cost exceeds budget | 171 | 84 |
| Modeled latency exceeds deadline | 40 | 15 |
| Accepted | 432 | 544 |
| Paired estimated spend | $0.450384 | $0.260526 |
| Paired mean modeled latency | 1,709 ms | 1,302 ms |

### Why match the requests?

The router can serve some tickets that a standard-only policy rejects. Comparing total bills would mix cost efficiency with changes in service volume. The [benchmark](benchmark.py) therefore compares the same accepted tickets and reports full-queue counts separately. At 0%, 40%, 80% and 100% complex traffic, modeled savings are 70.69%, 42.15%, 13.90% and 0%. Long simple requests still use the standard tier.

## Run on Python 3.11+

The default path uses only the standard library.

~~~sh
python gateway.py
python -m unittest -v
python benchmark.py
python report.py
~~~

The demo shows exactly what a provider sees after masking. The benchmark regenerates results.json. The standalone report requires no server. Edit [policy.json](policy.json) to change tier assumptions and rerun both scripts.

## Four decisions on the request path

1. **Access.** The host supplies a trusted role. A visitor sees public documents. Support and finance each have one additional scope. A mixed batch containing any missing or disallowed document is rejected in full.
2. **Minimization.** Mask matching emails and phone numbers in the question and retrieved context before calling a provider.
3. **Routing.** Compare and analyze tasks and inputs over 200 estimated tokens use the standard tier. Other tasks use the compact tier. Check the output cap, context size, budget and modeled deadline before dispatch.
4. **Response.** Reject empty or oversized outputs, mask contact details again and return a metadata-only audit record. The [tests](test_gateway.py) check that rejected requests never reach the provider.

## Local model smoke test

With a llama.cpp server serving a chat model on loopback port 18765 under alias smollm2, run **python local_demo.py**. The two profiles use the same local model for this wiring check. With SmolLM2 135M, the public question returned the 14-day window, the comparison returned the 3-day and 1-day delivery estimates, and the visitor's finance request was rejected before inference.

## Assumptions and limits

- [gateway.py](gateway.py) exposes a Python function for a trusted application. A production service would need authenticated identity, trusted task classification, provider timeouts, rate limits and a separately evaluated privacy layer.
- The masking patterns cover a narrow set of email and phone formats. They cannot certify that a prompt is free of personal data.
- Each four UTF-8 bytes count as approximately one token. The simulation multiplies input estimates and output caps by hypothetical unit prices. Latency is startup time plus output cap divided by throughput. Queueing, network and prompt prefill are excluded.
- Before using this router on customer traffic, compare task accuracy and actual tail latency on a labeled sample. A lower bill alone is insufficient.
