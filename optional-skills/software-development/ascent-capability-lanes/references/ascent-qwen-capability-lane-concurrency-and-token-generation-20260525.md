# Ascent Qwen capability lane concurrency and token-generation notes — 2026-05-25

Use this reference when wiring profile-scoped Ascent capability lanes onto the local model stack. It condenses the MiniMe/Ascent production findings into lane-routing rules; re-prove live endpoints before acting.

## Current production lanes to re-prove

```text
Qwen122 production / heavy local reasoning
base_url: http://100.69.62.27:8000/v1
health:   http://100.69.62.27:8000/health
model:    qwen
backend:  vLLM
container: vllm-qwen35
model path: /models/qwen35-122b-hybrid-int4fp8
backend max len: 262144
Hermes declared length used in profiles: 245760

Qwen36 35B fast / parallel worker
base_url: http://100.110.197.117:30038/v1
health:   http://100.110.197.117:30038/health
models:   qwen36-35b, qwen36-fast, qwen3.6-35b-a3b
backend:  vLLM
container: vllm-qwen36-sofia
backend max len: 262144
```

## Capability lane routing consequence

Use the 35B lane for many small or medium worker jobs:

- chunk summaries
- code/repo map chunks
- citation extraction
- log clustering
- first-pass document digests
- batch source triage
- first-pass code reasoning and implementation drafts
- structured transformations

Use Qwen122-prod only for guarded higher-value work:

- final local digest synthesis over selected artifacts
- sensitive local reasoning that should not leave the LAN/tailnet
- complex cross-section synthesis where 35B artifacts are insufficient
- second-pass validation and architecture planning
- deep reasoning where local context matters

Do not flood Qwen122-prod with background worker jobs by default; it may also serve Number2, Karina, and OpenWebUI.

## Concurrency lesson

MiniMe separated raw single-stream token generation from concurrent serving capacity:

```text
llama.cpp --parallel 1 serializes requests.
vLLM/SGLang provide real batching/concurrent request serving.
```

For capability lanes, benchmark and promote on:

```text
1 / 4 / 8 / 16 concurrent requests
aggregate tokens/sec
p95/p99 request latency
error/retry rate
artifact quality with citations
```

Do not judge a capability lane only by one prompt's token/sec.

## Qwen122 token-generation breakthrough

The Qwen122 production lane was initially slow even though the runtime was healthy. Broken signature:

```text
~28–32 tok/s
~611–630 MHz GPU clocks
~9–10 W power
~94% GPU utilization
vLLM optimizations apparently engaged
```

Root cause was a latched GB10 platform low-power/low-clock state. Driver changes did not resolve it. The durable fix pattern was:

```text
1. Stop model/container cleanly.
2. Cleanly power off host.
3. Physically remove AC / smart-plug off for 30–60 seconds.
4. Restore power and boot.
5. Verify clocks/power during generation before more driver/runtime surgery.
```

Post-fix proof on Qwen122 author harness Run 2 was target-class:

```text
Q&A:      ~51.9 tok/s
Code:     ~54.7 tok/s
JSON:     ~53.2 tok/s
Math:     ~49.6 tok/s
LongCode: ~56.8 tok/s
```

Diagnostic rule:

```text
High utilization + low watts + low clocks = suspect GB10 platform power latch.
Do AC drain before driver roulette.
```

## Hermes/vLLM tool-call production gate

Raw chat success is insufficient for Hermes profiles because Hermes can send `tool_choice: auto`. For Qwen3.x/Qwen122 vLLM lanes intended for Hermes tools, launch with:

```bash
--enable-auto-tool-choice \
--tool-call-parser qwen3_xml \
--default-chat-template-kwargs '{"enable_thinking": false}'
```

Promotion checklist:

1. `/health` returns 200.
2. `/v1/models` returns the expected aliases.
3. Raw chat smoke passes.
4. Raw OpenAI tool-call smoke returns structured `message.tool_calls`.
5. Hermes profile exact-token smoke passes.
6. Gateway restart/readback proves the intended bot/profile is using the endpoint.
7. Lane artifacts contain citations/provenance before agents act.
8. For non-digestion workloads (code assistance, drafts, plans): Hermes agent verified the output before acting.

## Pitfalls

- Do not treat stale Ascent memory/handoffs as live endpoint truth; re-prove health and `/v1/models`.
- Do not conflate vLLM health with Hermes readiness; tool parser flags matter.
- Do not route confidential material to OpenRouter/free overflow; use local lanes only.
- Do not make Qwen122 the default background digest worker merely because it is larger; reserve it for deeper local reasoning and synthesis.
- Do not claim vendor headline tok/s until the user's own box reproduces it with the author's harness and matched context.
