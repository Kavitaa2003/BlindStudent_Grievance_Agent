# Agent reliability upgrade

The original agent already had 13 JSON-dispatched tools, fallback intent routing, per-user conversation state and authenticated service-layer operations. The v2 work improves the trust boundary instead of adding an unnecessary orchestration framework.

## Changes
- Strict allowlist and argument validation at LLM dispatch and tool execution; the model cannot supply identity fields.
- Confirmation summaries are produced by the server; mixed or negated affirmative requests cannot authorize a mutation.
- Server-derived summaries are used after tool execution, rather than model-supplied claims.
- Read-notification changes now require confirmation.
- Local repository hygiene: dependencies, build artifacts, logs and tracked local .env removed from the v2 tree. The example settings remain. If any genuine credential was committed in older history, rotate it separately; history has not been rewritten.

## Actual results
8 new pure-Python tests passed. The fallback intent dataset has 47 illustrative hand-labeled examples in English, Marathi and Hindi, including 8 unknown/negated intents. 46/47 expected exact action matches; all 8 unknown/negated examples abstained. One ambiguous singular complaint-status question was routed to the complaint list rather than clarification. This small test set is intentionally not claimed as independent generalization performance.

The full backend suite, MongoDB operations, real Ollama tool selection, browser audio/accessibility behavior and frontend build were not rerun here because those target dependencies were unavailable. Prior 30 test functions remain intact. Before a resume claim of end-to-end agent reliability, install dependencies and rerun them. A real LLM benchmark should measure action exact match, argument validity, unsafe-action refusal, successful tool execution and latency on a held-out labeled corpus.

## Learning focus
Understand allowlists vs open-ended agents, schema validation, human-in-the-loop, tool result grounding, rule-based fallback, user-scoped state and why tool accuracy differs from end-to-end task success. No cloud deployment or paid AI API is needed.
