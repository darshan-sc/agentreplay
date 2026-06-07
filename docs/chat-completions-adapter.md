# OpenAI-Compatible Chat Completions Adapter

## Goal

Add deterministic record and replay support for:

```python
client.chat.completions.create(...)
```

One adapter should support OpenAI and providers that expose a compatible Chat
Completions API, including DeepSeek, OpenRouter, Together AI, Groq, and local
compatible endpoints.

This is an API-interface adapter, not a separate adapter for every model or
provider.

## Initial scope

- Non-streaming `chat.completions.create(...)` calls
- Record normalized requests and provider responses
- Replay without making a live API call
- Strictly fail on request mismatch or missing recordings
- Preserve response access such as:

  ```python
  response.choices[0].message.content
  ```

- Support custom `base_url` values and arbitrary model names
- Apply existing cassette privacy and hashing behavior

## Out of scope

- Streaming responses
- Provider-specific APIs that are not Chat Completions compatible
- Automatic retries or live fallback during replay

## Implementation plan

1. Extract the shared OpenAI interception lifecycle from the existing Responses
   API hook.
2. Add a Chat Completions request normalizer covering messages, model, tools,
   tool choice, response format, temperature, token limits, and other
   replay-relevant parameters.
3. Serialize successful responses, tool calls, usage, finish reasons, and
   errors into the existing cassette event format.
4. Reconstruct an OpenAI-compatible Chat Completion response object during
   replay.
5. Ensure replay never calls the configured provider endpoint.
6. Add tests using fake OpenAI-compatible clients and response objects.
7. Add a DeepSeek example configured through the OpenAI Python SDK:

   ```python
   client = OpenAI(
       api_key=os.environ["DEEPSEEK_API_KEY"],
       base_url="https://api.deepseek.com",
   )
   ```

## Acceptance criteria

- A DeepSeek Chat Completions request can be recorded once and replayed offline.
- The same cassette rejects changed messages, model, tools, or relevant
  parameters.
- Replay works without `DEEPSEEK_API_KEY`.
- Replay cannot silently contact DeepSeek or another live provider.
- Existing OpenAI Responses API behavior and tests remain unchanged.
- Documentation clearly distinguishes Responses API support from
  OpenAI-compatible Chat Completions support.
