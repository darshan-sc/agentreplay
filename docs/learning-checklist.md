# AgentCassette Learning Checklist

This is a running mastery tracker. A box is checked only after the learner can
explain the idea in their own words and handle the stage quiz.

## Stage 1: Problem and Motivation

- [x] Explain why LLM-agent workflows are difficult to test reliably.
- [x] Explain why cassettes are useful beyond passive logs.
- [x] Distinguish cassettes from handwritten mocks and observability traces.
- [x] Explain why replay cannot prove future live-model behavior.
- [x] Describe workflow drift: input, model, params, order, skipped calls,
      extra calls, and unconsumed recorded calls.
- [x] Explain the loop: record, validate, inspect, replay, diff, tests.
- [x] Explain how feature branches built the product incrementally.
- [x] Explain what is auto-recorded today versus what is explicit.
- [ ] Give a crisp definition of "fail loudly" during replay.

## Stage 2: Architecture and Boundaries

- [ ] Explain why Python owns OpenAI SDK runtime recording and replay.
- [ ] Explain why Go owns cassette validation, inspection, diffing, and CLI
      orchestration.
- [ ] Explain why the JSONL cassette is the boundary between Python and Go.
- [ ] Trace a record run from CLI invocation to validated cassette.
- [ ] Trace a replay run from CLI invocation to offline response.

## Stage 3: Cassette Contract

- [ ] Explain the `trace.start` / `trace.end` envelope.
- [ ] Explain `llm.call` / `llm.response` span pairing.
- [ ] Explain tool and agent-step events.
- [ ] Explain canonical input/output hashes.
- [ ] Explain validation edge cases for malformed cassettes.

## Stage 4: Replay Matching

- [ ] Explain ordered replay matching.
- [ ] Explain what fields determine whether an LLM request matches.
- [ ] Explain mismatch, exhaustion, malformed-response, and unused-call errors.
- [ ] Walk through the Go and Python replay implementations.

## Stage 5: Privacy Boundary

- [ ] Explain why cassette data creates privacy risk.
- [ ] Compare `safe`, `hide_all`, and `transform`.
- [ ] Explain why hashing happens after sanitization.
- [ ] Explain how privacy affects replay, inspectability, and diff quality.

## Stage 6: CLI, Diffing, and Generated Tests

- [ ] Explain each CLI command and the environment-variable contract.
- [ ] Explain what cassette diffing compares and what it cannot prove.
- [ ] Explain how generated pytest files currently validate replay artifacts.
- [ ] Explain process failure behavior and exit-code implications.

## Stage 7: Broader Context and Developer UX

- [x] Explain current developer UX friction: explicit context selection,
      environment-variable branching, and replay-only OpenAI client setup.
- [x] Explain why `openai_session()` and `openai_client()` would simplify
      adoption.
- [ ] Explain how OTel/OpenInference import changes the product story toward a
      cassette-centered system.
- [ ] Explain what AgentCassette can detect in CI.
- [ ] Explain what AgentCassette intentionally does not solve yet.

## Session Notes

- Learner understands the core motivation: cassettes are approved baselines for
  realistic agent workflows, not merely logs.
- Learner understands that replay is like a recorded integration-test fixture:
  failures require review before updating the cassette.
- Learner understands that OpenAI Responses calls are auto-recorded inside the
  hook context, while tools are explicit because tool APIs vary.
- Developer UX notes reviewed: current examples require manual mode branching
  and replay client setup; planned improvement is high-level `openai_session()`
  plus `openai_client()` before OTel import work.
- Implemented `openai_session()` as the CLI-aware high-level context helper and
  `openai_client()` as the replay-friendly OpenAI client constructor. Examples
  now use the high-level API instead of manual record/replay branching.
