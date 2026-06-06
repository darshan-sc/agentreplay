# Releasing AgentCassette

AgentCassette is published as platform-specific Python wheels. Each wheel contains
the Python runtime and the Go CLI, so users install both with:

```bash
python -m pip install agentcassette
```

## One-time PyPI setup

Create an `agentcassette` project on PyPI and configure a trusted publisher
with:

- Owner: `darshan-sc`
- Repository: `agentcassette`
- Workflow: `release.yml`
- Environment: `pypi`

Protect the `pypi` GitHub environment if releases should require approval.

## Publish a release

1. Update `version` in `python/pyproject.toml`.
2. Merge the change to `main` and confirm the `Test and release` workflow passes.
3. Create and push a matching version tag:

   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```

The tag builds and smoke-tests wheels for Linux x86-64 and ARM64, macOS x86-64
and ARM64, and Windows x86-64 before publishing them to PyPI.
