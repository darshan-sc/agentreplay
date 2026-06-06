from __future__ import annotations

import os
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "python"))

from agentcassette import openai_client, openai_session


def main() -> None:
    load_env_file(repo_root / ".env.local")

    mode = os.getenv("AGENTCASSETTE_MODE") or "record"
    cassette_path = Path(os.getenv("AGENTCASSETTE_CASSETTE", str(repo_root / "tmp" / "openai-smoke.agentcassette.jsonl")))
    client = openai_client(mode=mode)
    verb = {"record": "wrote", "replay": "replayed"}.get(mode, "ran")

    with openai_session(cassette_path, mode=mode, name="openai-smoke"):
        response = client.responses.create(
            model=os.getenv("AGENTCASSETTE_OPENAI_MODEL", "gpt-4.1-mini"),
            input="Reply with exactly: agentcassette-ok",
            temperature=0,
            max_output_tokens=16,
        )

    print(f"{verb} {cassette_path}")
    print(f"response: {response.output_text}")


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key.removeprefix("export ").strip()
        value = value.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = value


if __name__ == "__main__":
    main()
