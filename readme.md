# AgentCassette

[![PyPI](https://img.shields.io/pypi/v/agentcassette)](https://pypi.org/project/agentcassette/)
[![Python](https://img.shields.io/pypi/pyversions/agentcassette)](https://pypi.org/project/agentcassette/)
[![Test and release](https://github.com/darshan-sc/agentcassette/actions/workflows/release.yml/badge.svg)](https://github.com/darshan-sc/agentcassette/actions/workflows/release.yml)

VCR-style deterministic regression testing for LLM agents.

AgentCassette records an agent run into a portable `.agentcassette.jsonl` cassette, then lets you replay it offline, validate it, inspect it, and diff it against future runs. It turns flaky, expensive, hard-to-debug LLM workflows into concrete artifacts you can review in Git, run in CI, and use as regression tests.

## Why it matters

LLM agents are powerful because they can branch, call tools, retrieve context, and adapt. That same power makes them painful to test. A small prompt change, model change, SDK change, or hidden input change can quietly move the whole workflow.

AgentCassette gives you a simple loop:

1. Record a real run once.
2. Save the cassette.
3. Replay the same LLM responses offline.
4. Diff new behavior against known-good behavior.
5. Fail loudly when the workflow drifts.

No silent live fallback. No guessing what changed. Just a readable timeline of what the agent asked for, what it got back, and where a later run diverged.

## What it does today

- Records non-streaming OpenAI `client.responses.create(...)` calls from Python.
- Replays recorded OpenAI responses offline.
- Writes versioned JSONL cassettes that are easy to inspect and diff.
- Sanitizes cassette payloads before writing and hashes sanitized payloads.
- Validates cassette structure, event order, spans, and trace consistency.
- Diffs two cassettes to expose replay-relevant changes.
- Generates pytest regression files from one or more cassettes.
- Records Python agent step and tool span events alongside LLM calls.
- Provides a Go CLI for `record`, `replay`, `validate`, `inspect`, `diff`, and `generate-tests`.
- Provides Python context managers for direct OpenAI record/replay hooks.

## Install

AgentCassette is published on [PyPI](https://pypi.org/project/agentcassette/).

Requirements:

- Python 3.11 or newer
- macOS (Intel or Apple Silicon), Linux (x86-64 or ARM64), or Windows x86-64

Install the Python runtime and bundled CLI together:

```bash
python -m pip install agentcassette
agentcassette --help
```

The PyPI distribution, Python import, and CLI command are all named
`agentcassette`.

## Quickstart

Create `app.py`:

```python
from agentcassette import openai_client, openai_session

client = openai_client()

with openai_session(name="quickstart"):
    response = client.responses.create(
        model="gpt-4.1-mini",
        input="Reply with exactly: cassette-ready",
        temperature=0,
        max_output_tokens=16,
    )

print(response.output_text)
```

Record one live run, then replay it offline:

```bash
export OPENAI_API_KEY=...
agentcassette record --out traces/run.agentcassette.jsonl -- python app.py
agentcassette replay traces/run.agentcassette.jsonl -- python app.py
```

Replay does not need an OpenAI API key and never silently falls back to a live
call. It fails if the application makes a different request, changes call
order, or leaves recorded exchanges unused.

Inspect the recorded run:

```bash
agentcassette validate traces/run.agentcassette.jsonl
agentcassette inspect traces/run.agentcassette.jsonl
```

## Generate pytest regression tests

Generate a pytest file from one or more cassettes:

```bash
agentcassette generate-tests traces/run.agentcassette.jsonl \
  --framework pytest \
  --out tests/test_agent_cassettes.py
pytest tests/test_agent_cassettes.py
```

The generated tests call `agentcassette.pytest.replay_case(...)`, which loads each cassette and checks that its recorded LLM exchanges are usable for offline replay. With `pytest` installed, run the generated file like any other pytest test module.

## Python API

Use the hooks directly when you want record/replay behavior inside your own test or script.

```python
from openai import OpenAI
from agentcassette import recording_openai, replaying_openai

client = OpenAI()

with recording_openai("traces/run.agentcassette.jsonl", name="smoke-test"):
    response = client.responses.create(
        model="gpt-4.1-mini",
        input="Reply with exactly: agentcassette-ok",
        temperature=0,
        max_output_tokens=16,
    )

with replaying_openai("traces/run.agentcassette.jsonl"):
    response = client.responses.create(
        model="gpt-4.1-mini",
        input="Reply with exactly: agentcassette-ok",
        temperature=0,
        max_output_tokens=16,
    )
```

Record agent and tool events in the same cassette:

```python
from agentcassette import record_agent_step, recording_openai, recording_tool

with recording_openai("traces/run.agentcassette.jsonl", name="agent"):
    record_agent_step("lookup", input={"query": "refund policy"})
    with recording_tool("search_docs", input={"query": "refund policy"}) as tool:
        tool.set_output({"result": "Refunds require the original order number."})
```

## Payload privacy

The default recorder privacy mode is `safe`: AgentCassette recursively drops common secret-bearing keys, redacts common secret-like strings, writes the sanitized payload, and recalculates hashes from the sanitized payload.

For highly sensitive prompts or tool outputs, use `hide_all`:

```python
with recording_openai("traces/private.agentcassette.jsonl", privacy="hide_all"):
    ...
```

For domain-specific private data, use `transform` with your own sanitizer:

```python
with recording_openai("traces/run.agentcassette.jsonl", privacy="transform", sanitizer=my_sanitizer):
    ...
```

See [Payload privacy](docs/payload-privacy.md) for the exact behavior and tradeoffs.

## CLI

```text
agentcassette records, replays, diffs, and tests LLM-agent runs.

Usage:
  agentcassette validate <cassette.agentcassette.jsonl>
  agentcassette inspect <cassette.agentcassette.jsonl>
  agentcassette record --out <cassette.agentcassette.jsonl> -- <command> [args...]
  agentcassette replay <cassette.agentcassette.jsonl> -- <command> [args...]
  agentcassette diff <before.agentcassette.jsonl> <after.agentcassette.jsonl>
  agentcassette generate-tests <cassette...> --framework pytest --out <file>
```

The CLI passes these environment variables to the child process:

- `AGENTCASSETTE_MODE=record` or `AGENTCASSETTE_MODE=replay`
- `AGENTCASSETTE_CASSETTE=<cassette path>`
- `AGENTCASSETTE_RECORD_OUT=<cassette path>` during record
- `AGENTCASSETTE_REPLAY_PATH=<cassette path>` during replay

## Cassette format

An AgentCassette cassette is JSONL: one event per line, versioned, append-only, and friendly to code review.

```jsonl
{"schema_version":"0.1","event":"trace.start","trace_id":"tr_123","name":"paper_qa","metadata":{"framework":"langgraph","prompt_version":"rag-v1"}}
{"schema_version":"0.1","event":"llm.call","span_id":"sp_1","provider":"openai","model":"gpt-4.1-mini","input_hash":"sha256:abc","params":{"temperature":0}}
{"schema_version":"0.1","event":"llm.response","span_id":"sp_1","output":{"text":"The paper argues..."},"usage":{"input_tokens":842,"output_tokens":136},"latency_ms":1180}
{"schema_version":"0.1","event":"trace.end","trace_id":"tr_123","status":"success","output_hash":"sha256:def"}
```

The format is intentionally framework-neutral. Go owns cassette validation, diffing, replay matching, and CLI orchestration. Python owns the first runtime hooks.

## Current scope

Implemented:

- `agentcassette validate`
- `agentcassette inspect`
- `agentcassette diff`
- `agentcassette record`
- `agentcassette replay`
- `agentcassette generate-tests`
- Versioned JSONL cassette reader and writer
- Cassette validator with trace/span consistency checks
- Deterministic JSON hash helpers
- In-process LLM replay index and request matching
- Python OpenAI non-streaming recording and replay hooks
- Python agent step and tool span recording helpers
- Payload privacy modes: `safe`, `hide_all`, and `transform`
- Pytest regression test generation
- LangGraph-style demo agent
- Synthetic sample cassette

Planned next:

- Broader adapter support
- Streaming replay

Not in v0.1:

- Dashboard
- Hosted service
- Server, Postgres, Redis, or auth
- Broad framework adapter coverage

## Development

Contributing requires Go 1.22 or newer and Python 3.11 or newer.

```bash
git clone https://github.com/darshan-sc/agentcassette.git
cd agentcassette
make setup
make test
```

Use `make setup-all` to install the optional LangGraph dependency. Build a
local CLI with `make build-cli`, or build a platform wheel with
`make build-wheel`.

Release maintainers should follow [the release guide](docs/releasing.md).

## Docs

- [Cassette format](docs/cassette-format.md)
- [Replay semantics](docs/replay-semantics.md)
- [Payload privacy](docs/payload-privacy.md)
- [Architecture](docs/architecture.md)
- [Planned Chat Completions adapter](docs/chat-completions-adapter.md)
