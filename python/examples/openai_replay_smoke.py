from __future__ import annotations

import os
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "python"))

from agentcassette import openai_client, openai_session
from openai_record_smoke import load_env_file


def main() -> None:
    load_env_file(repo_root / ".env.local")

    cassette_path = Path(os.getenv("AGENTCASSETTE_CASSETTE", str(repo_root / "tmp" / "openai-smoke.agentcassette.jsonl")))
    client = openai_client(mode="replay")

    with openai_session(cassette_path, mode="replay"):
        response = client.responses.create(
            model=os.getenv("AGENTCASSETTE_OPENAI_MODEL", "gpt-4.1-mini"),
            input="Reply with exactly: agentcassette-ok",
            temperature=0,
            max_output_tokens=16,
        )

    print(f"replayed {cassette_path}")
    print(f"response: {response.output_text}")


if __name__ == "__main__":
    main()
