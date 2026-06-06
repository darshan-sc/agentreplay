# Architecture

AgentCassette is a deterministic replay system for LLM agent runs. The central idea is simple: turn one live agent execution into a portable cassette, then use that cassette to replay, validate, diff, and regression-test future executions.

## System View

```mermaid
flowchart TB
    UserAgent["User agent code\nLangGraph / custom Python / OpenAI SDK"]
    PyAPI["agentcassette Python API\nrecording_openai / replaying_openai\nrecord_agent_step / recording_tool"]
    OpenAIHook["OpenAI Responses.create patch\nrecord live calls or replay stored responses"]
    PyWriter["Python CassetteWriter\nsanitize, hash, validate, write JSONL"]
    Cassette[("*.agentcassette.jsonl cassette\nversioned event log")]
    GoCLI["Go CLI\nrecord / replay / validate / inspect / diff / generate-tests"]
    GoCore["Go cassette core\nreader / validator / replay index / diff / testgen"]
    PytestGen["Generated pytest regression file"]
    CI["CI / local test run"]
    OpenAI["OpenAI API"]

    UserAgent --> PyAPI
    PyAPI --> OpenAIHook
    OpenAIHook -->|record mode live request| OpenAI
    OpenAIHook -->|recorded events| PyWriter
    PyWriter --> Cassette

    GoCLI --> GoCore
    GoCore --> Cassette
    GoCore --> PytestGen
    PytestGen --> CI
    CI --> GoCLI

    GoCLI -->|sets AGENTCASSETTE_MODE and cassette path| UserAgent
    OpenAIHook -->|replay mode recorded response| UserAgent
```

The cassette is the system boundary. Python can record and replay live runtime behavior, but Go is the authoritative toolchain for cassette validation, diffing, CLI orchestration, and generated tests.

## Component Responsibilities

```mermaid
flowchart LR
    subgraph PythonRuntime["Python runtime"]
        API["Public API\n__init__.py"]
        Hook["openai_hook.py\npatch, record, replay"]
        PyCassette["cassette_writer.py\nJSONL writer"]
        PyPrivacy["privacy.py\nsanitize payloads"]
        PyHash["hashing.py\ncanonical SHA-256"]
        PyPytest["pytest.py\nreplay_case helper"]
    end

    subgraph GoCore["Go cassette core"]
        Event["event.go / reader.go\nJSONL events"]
        Validator["validator.go\nschema and span checks"]
        Replay["replay.go\nordered LLM matching"]
        Diff["diff.go\nreplay-relevant changes"]
        Writer["writer.go / privacy.go\nsafe event writing"]
        Testgen["testgen.go\ngenerated pytest"]
    end

    subgraph CLI["Go CLI"]
        Main["cmd/agentcassette/main.go\ncommands and child process env"]
    end

    API --> Hook
    Hook --> PyCassette
    PyCassette --> PyPrivacy
    Hook --> PyPrivacy
    Hook --> PyHash
    PyCassette --> PyHash
    PyPytest --> Hook

    Main --> Validator
    Main --> Replay
    Main --> Diff
    Main --> Testgen
    Validator --> Event
    Replay --> Event
    Diff --> Replay
    Writer --> Validator
    Writer --> Event
```

## Record Sequence

```mermaid
sequenceDiagram
    participant User as User
    participant CLI as Go CLI
    participant App as Python app
    participant Hook as recording_openai
    participant Writer as CassetteWriter
    participant API as OpenAI API
    participant GoVal as Go validator
    participant File as replay.jsonl

    User->>CLI: agentcassette record --out run.agentcassette.jsonl -- python app.py
    CLI->>File: create/truncate with 0600 permissions
    CLI->>App: run child with AGENTCASSETTE_MODE=record
    App->>Hook: enter recording_openai(path)
    Hook->>Writer: open writer
    Writer->>File: trace.start
    Hook->>Hook: patch Responses.create
    App->>Hook: client.responses.create(...)
    Hook->>Writer: llm.call with sanitized input_hash
    Hook->>API: original live OpenAI call
    API-->>Hook: live response
    Hook->>Writer: llm.response with sanitized output
    App->>Hook: exit context
    Hook->>Writer: trace.end
    CLI->>GoVal: validate cassette
    GoVal->>File: read JSONL events
    GoVal-->>CLI: valid or errors
```

Key choice: the child process owns runtime instrumentation, while the parent Go CLI owns process orchestration and post-run validation. This keeps runtime hooks thin and language-specific, while cassette artifact rules stay centralized.

## Replay Sequence

```mermaid
sequenceDiagram
    participant User as User
    participant CLI as Go CLI
    participant GoVal as Go validator
    participant App as Python app
    participant Replayer as replaying_openai
    participant Index as Python ReplayIndex
    participant File as replay.jsonl

    User->>CLI: agentcassette replay run.agentcassette.jsonl -- python app.py
    CLI->>GoVal: validate cassette before child starts
    GoVal->>File: read JSONL events
    GoVal-->>CLI: valid
    CLI->>App: run child with AGENTCASSETTE_MODE=replay
    App->>Replayer: enter replaying_openai(path)
    Replayer->>File: read cassette events
    Replayer->>Index: build ordered LLM exchanges
    Replayer->>Replayer: patch Responses.create
    App->>Replayer: client.responses.create(...)
    Replayer->>Index: match provider, model, input_hash, params
    Index-->>Replayer: recorded exchange or divergence
    Replayer-->>App: RecordedOpenAIResponse
    App->>Replayer: exit context
    Replayer->>Index: assert all exchanges consumed
```

Key choice: replay is order-sensitive. The next live request attempt must match the next recorded LLM exchange. This makes workflow drift obvious instead of trying to perform fuzzy matching.

## Cassette Lifecycle

```mermaid
stateDiagram-v2
    [*] --> LiveRun
    LiveRun --> RecordEvents: Python hook active
    RecordEvents --> Sanitize: safe / hide_all / transform
    Sanitize --> Hash: hash sanitized payloads
    Hash --> WriteCassette: JSONL event per line
    WriteCassette --> Validate: Go validator
    Validate --> ReviewableArtifact: valid cassette
    Validate --> FailedRun: invalid cassette
    ReviewableArtifact --> Replay: offline run
    ReviewableArtifact --> Diff: compare future cassette
    ReviewableArtifact --> GenerateTests: pytest regression
    Replay --> Passed: all requests match and consumed
    Replay --> Diverged: mismatch, exhaustion, or unused exchange
```

## Cassette Event Model

```mermaid
flowchart TB
    TraceStart["trace.start\ntrace_id, name"]
    AgentStep["agent.step\nname, optional input/output"]
    LLMCall["llm.call\nspan_id, provider, model, input_hash, params"]
    LLMResponse["llm.response\nspan_id, output or output_hash or error"]
    ToolCall["tool.call\nspan_id, name, input"]
    ToolResponse["tool.response\nspan_id, output or error"]
    RetrievalCall["retrieval.call\nspan_id, query or input_hash"]
    RetrievalResponse["retrieval.response\nspan_id, documents or output_hash"]
    Error["error\nmessage"]
    TraceEnd["trace.end\ntrace_id, status, optional output_hash"]

    TraceStart --> AgentStep
    TraceStart --> LLMCall
    TraceStart --> ToolCall
    TraceStart --> RetrievalCall
    LLMCall --> LLMResponse
    ToolCall --> ToolResponse
    RetrievalCall --> RetrievalResponse
    AgentStep --> TraceEnd
    LLMResponse --> TraceEnd
    ToolResponse --> TraceEnd
    RetrievalResponse --> TraceEnd
    Error --> TraceEnd
```

The event set is intentionally framework-neutral. LangGraph is demonstrated as a user workflow, not embedded as a required cassette concept.

## Privacy Boundary

```mermaid
flowchart LR
    Raw["Raw runtime data\nprompts, params, headers, tool payloads"]
    Drop["Drop secret-bearing keys\napi_key, token, cookie, auth, etc."]
    Redact["Redact secret-like strings\nBearer, sk-, private keys, credential URLs"]
    Normalize["Normalize to JSON-safe payloads\nunsupported values become marker objects"]
    Hash["Hash sanitized payloads\ninput_hash / output_hash"]
    Disk["Write cassette to disk"]

    Raw --> Drop --> Redact --> Normalize --> Hash --> Disk

    Raw -. hide_all .-> Hidden["Keep envelope only\nhidden placeholders\nno output_hash"]
    Hidden --> Disk
```

Privacy decisions:

- Default `safe` mode preserves useful replay/debug payloads while removing common secrets.
- `hide_all` favors confidentiality over inspectability and diff quality.
- `transform` lets users encode domain-specific policy before built-in sanitization runs.
- Writers recalculate hashes after sanitization, so raw-content hashes do not survive by accident.
- Cassettes are ignored by git by default, except the synthetic sample cassette.

## Why Go Plus Python

```mermaid
flowchart TB
    RuntimeNeed["Runtime integration needs SDK monkey-patching\nand direct access to Python agent code"]
    PythonChoice["Python runtime hooks"]
    ArtifactNeed["Artifact tooling needs fast standalone CLI\nvalidation, diffing, generation"]
    GoChoice["Go cassette CLI/core"]
    Contract["Shared JSONL cassette contract"]

    RuntimeNeed --> PythonChoice
    ArtifactNeed --> GoChoice
    PythonChoice --> Contract
    GoChoice --> Contract
```

The design keeps each language in the place where it has leverage:

- Python is close to OpenAI SDK calls and agent frameworks.
- Go gives a simple installable CLI shape and strict cassette tooling.
- JSONL prevents a hard runtime dependency between Go and Python.

## Design Tradeoffs

| Choice | Why it helps | Cost |
| --- | --- | --- |
| JSONL cassettes | Easy to diff, stream, inspect, and generate | Schema evolution must be handled carefully |
| Strict ordered replay | Makes workflow drift obvious | Does not tolerate reordered equivalent calls |
| Hash request payloads | Avoids storing full prompt in `llm.call` | Plain hashes can leak low-entropy values by guessing |
| Store response output | Enables offline replay | Requires privacy controls |
| Go validates cassettes | Single artifact authority for CLI workflows | Python replay has a partial parallel validator |
| Python monkey-patching | Minimal user-code integration | Sensitive to OpenAI SDK internal shape |
| Generated pytest files | Easy CI adoption | Generated tests validate cassette replayability, not full workflow execution |
| LangGraph as example | Keeps core framework-neutral | No deep LangGraph adapter yet |

## Failure Modes To Think About

```mermaid
flowchart TB
    Start["Run replay"]
    Valid{"Cassette valid?"}
    Patch{"Can patch OpenAI?"}
    Match{"Next request matches?"}
    Response{"Recorded response replayable?"}
    Exhausted{"All recorded exchanges consumed?"}
    Pass["Replay passed"]
    FailValidate["Fail before child run"]
    FailPatch["Fail entering context"]
    FailDiverge["Fail with divergence"]
    FailResponse["Fail: response missing output or has error"]
    FailUnused["Fail on context exit"]

    Start --> Valid
    Valid -- no --> FailValidate
    Valid -- yes --> Patch
    Patch -- no --> FailPatch
    Patch -- yes --> Match
    Match -- no --> FailDiverge
    Match -- yes --> Response
    Response -- no --> FailResponse
    Response -- yes --> Exhausted
    Exhausted -- no --> FailUnused
    Exhausted -- yes --> Pass
```

These failure modes are intentional. AgentCassette should fail loudly when a workflow is not the workflow that was recorded.

## Extension Points

```mermaid
flowchart LR
    NewProvider["New provider adapter"]
    NewEvent["New event type"]
    NewPrivacy["New privacy policy"]
    NewMatcher["New replay matching rule"]
    NewOutput["New generated test target"]

    NewProvider --> PyHook["Add runtime hook\nnormalize request/response\nwrite existing event types"]
    NewEvent --> Schema["Update Go/Python event sets\nvalidators\ndocs\ntests"]
    NewPrivacy --> Privacy["Update Go/Python privacy helpers\ncontract tests"]
    NewMatcher --> Replay["Update Go replay.go\nPython ReplayIndex\nreplay tests"]
    NewOutput --> Testgen["Update Go testgen\nadd generation tests"]
```

The safest way to extend the project is to keep the cassette contract stable first, then add runtime adapters around it.

## Deferred Architecture

These are deliberately outside v0.1:

- Streaming replay.
- Hosted service.
- Dashboard.
- Server-side trace storage.
- Postgres or Redis.
- Auth.
- Broad framework adapter coverage.
- OTLP daemon.

The current project is an artifact-first local tool. That focus is why it can be useful without infrastructure.
