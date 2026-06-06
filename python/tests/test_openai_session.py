from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentcassette import openai_client, openai_session
from agentcassette.openai_hook import OpenAIHookError, OpenAIReplayDivergenceError


class FakeResponse:
    output_text = "Hello from high-level API."


class FakeResponses:
    def create(self, **kwargs):
        return FakeResponse()


class OfflineResponses:
    def create(self, **kwargs):
        raise AssertionError("live OpenAI method should not be called during replay")


class OpenAISessionTests(unittest.TestCase):
    def test_no_mode_returns_noop_context(self) -> None:
        original = FakeResponses.create
        fake = FakeResponses()

        with patch.dict(os.environ, {}, clear=True):
            with openai_session(patch_target=(FakeResponses, "create")):
                response = fake.create(model="gpt-4.1-mini", input="Say hello")

        self.assertIs(FakeResponses.create, original)
        self.assertIsInstance(response, FakeResponse)

    def test_record_mode_uses_env_cassette_and_forwards_options(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            cassette = Path(tempdir) / "record.agentcassette.jsonl"
            fake = FakeResponses()

            with patch.dict(
                os.environ,
                {
                    "AGENTCASSETTE_MODE": "record",
                    "AGENTCASSETTE_CASSETTE": str(cassette),
                },
                clear=True,
            ):
                with openai_session(
                    name="high-level",
                    metadata={"source": "test"},
                    patch_target=(FakeResponses, "create"),
                ):
                    fake.create(
                        model="gpt-4.1-mini",
                        input="Say hello",
                        temperature=0,
                    )

            events = _read_events(cassette)
            self.assertEqual(
                [event["event"] for event in events],
                ["trace.start", "llm.call", "llm.response", "trace.end"],
            )
            self.assertEqual(events[0]["name"], "high-level")
            self.assertEqual(events[0]["metadata"]["source"], "test")

    def test_replay_mode_uses_env_cassette(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            cassette = Path(tempdir) / "replay.agentcassette.jsonl"
            fake = FakeResponses()
            with openai_session(cassette, mode="record", patch_target=(FakeResponses, "create")):
                fake.create(model="gpt-4.1-mini", input="Say hello", temperature=0)

            offline = OfflineResponses()
            with patch.dict(
                os.environ,
                {
                    "AGENTCASSETTE_MODE": "replay",
                    "AGENTCASSETTE_CASSETTE": str(cassette),
                },
                clear=True,
            ):
                with openai_session(patch_target=(OfflineResponses, "create")):
                    response = offline.create(
                        model="gpt-4.1-mini",
                        input="Say hello",
                        temperature=0,
                    )

            self.assertEqual(response.output_text, "Hello from high-level API.")

    def test_explicit_path_and_mode_override_environment(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            cassette = Path(tempdir) / "explicit.agentcassette.jsonl"
            fake = FakeResponses()

            with patch.dict(os.environ, {"AGENTCASSETTE_MODE": "replay"}, clear=True):
                with openai_session(
                    cassette,
                    mode="record",
                    patch_target=(FakeResponses, "create"),
                ):
                    fake.create(model="gpt-4.1-mini", input="Say hello")

            self.assertTrue(cassette.exists())

    def test_missing_cassette_path_errors_in_record_or_replay_mode(self) -> None:
        for mode in ("record", "replay"):
            with self.subTest(mode=mode):
                with patch.dict(os.environ, {"AGENTCASSETTE_MODE": mode}, clear=True):
                    with self.assertRaisesRegex(OpenAIHookError, "AGENTCASSETTE_CASSETTE"):
                        openai_session()

    def test_unsupported_mode_errors(self) -> None:
        with patch.dict(os.environ, {"AGENTCASSETTE_MODE": "inspect"}, clear=True):
            with self.assertRaisesRegex(OpenAIHookError, "unsupported AGENTCASSETTE_MODE"):
                openai_session(path="unused.agentcassette.jsonl")

    def test_replay_still_fails_loudly_for_mismatched_request(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            cassette = Path(tempdir) / "mismatch.agentcassette.jsonl"
            fake = FakeResponses()
            with openai_session(cassette, mode="record", patch_target=(FakeResponses, "create")):
                fake.create(model="gpt-4.1-mini", input="Say hello")

            offline = OfflineResponses()
            with self.assertRaises(OpenAIReplayDivergenceError):
                with openai_session(
                    cassette,
                    mode="replay",
                    patch_target=(OfflineResponses, "create"),
                ):
                    offline.create(model="gpt-4.1-mini", input="Changed prompt")


class OpenAIClientTests(unittest.TestCase):
    def test_openai_client_uses_dummy_key_only_in_replay_without_credentials(self) -> None:
        module = _fake_openai_module()
        with patch.dict(sys.modules, {"openai": module}):
            with patch.dict(os.environ, {"AGENTCASSETTE_MODE": "replay"}, clear=True):
                client = openai_client()

        self.assertEqual(client.kwargs, {"api_key": "agentcassette-offline"})

    def test_openai_client_uses_existing_env_key_in_replay(self) -> None:
        module = _fake_openai_module()
        with patch.dict(sys.modules, {"openai": module}):
            with patch.dict(
                os.environ,
                {"AGENTCASSETTE_MODE": "replay", "OPENAI_API_KEY": "sk-env"},
                clear=True,
            ):
                client = openai_client()

        self.assertEqual(client.kwargs, {"api_key": "sk-env"})

    def test_openai_client_preserves_explicit_api_key(self) -> None:
        module = _fake_openai_module()
        with patch.dict(sys.modules, {"openai": module}):
            with patch.dict(
                os.environ,
                {"AGENTCASSETTE_MODE": "replay", "OPENAI_API_KEY": "sk-env"},
                clear=True,
            ):
                client = openai_client(api_key="sk-explicit", organization="org")

        self.assertEqual(client.kwargs, {"api_key": "sk-explicit", "organization": "org"})

    def test_openai_client_does_not_inject_dummy_key_outside_replay(self) -> None:
        module = _fake_openai_module()
        with patch.dict(sys.modules, {"openai": module}):
            with patch.dict(os.environ, {}, clear=True):
                client = openai_client(timeout=30)

        self.assertEqual(client.kwargs, {"timeout": 30})

    def test_openai_client_accepts_explicit_replay_mode(self) -> None:
        module = _fake_openai_module()
        with patch.dict(sys.modules, {"openai": module}):
            with patch.dict(os.environ, {}, clear=True):
                client = openai_client(mode="replay")

        self.assertEqual(client.kwargs, {"api_key": "agentcassette-offline"})


def _fake_openai_module():
    module = types.ModuleType("openai")

    class FakeOpenAI:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

    module.OpenAI = FakeOpenAI
    return module


def _read_events(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


if __name__ == "__main__":
    unittest.main()
