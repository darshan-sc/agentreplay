"""High-level OpenAI integration helpers for AgentCassette."""

from __future__ import annotations

import os
from contextlib import nullcontext
from os import PathLike
from typing import Any, Mapping

from .openai_hook import OpenAIHookError, recording_openai, replaying_openai
from .privacy import PrivacyMode


def openai_session(
    path: str | PathLike[str] | None = None,
    *,
    mode: str | None = None,
    name: str = "openai",
    metadata: Mapping[str, Any] | None = None,
    privacy: PrivacyMode = "safe",
    sanitizer=None,
    patch_target: tuple[type, str] | None = None,
):
    """Return the correct OpenAI record/replay context for the current CLI mode.

    When AgentCassette CLI environment variables are absent, this returns a no-op
    context so normal application runs behave normally.
    """

    selected_mode = mode if mode is not None else os.getenv("AGENTCASSETTE_MODE")
    if selected_mode in (None, ""):
        return nullcontext()

    cassette_path = path if path is not None else os.getenv("AGENTCASSETTE_CASSETTE")
    if not cassette_path:
        raise OpenAIHookError(
            "AGENTCASSETTE_CASSETTE is required when AGENTCASSETTE_MODE is "
            f"{selected_mode!r}"
        )

    if selected_mode == "record":
        return recording_openai(
            cassette_path,
            name=name,
            metadata=metadata,
            privacy=privacy,
            sanitizer=sanitizer,
            patch_target=patch_target,
        )
    if selected_mode == "replay":
        return replaying_openai(
            cassette_path,
            privacy=privacy,
            sanitizer=sanitizer,
            patch_target=patch_target,
        )

    raise OpenAIHookError(f"unsupported AGENTCASSETTE_MODE {selected_mode!r}")


def openai_client(*, mode: str | None = None, **kwargs):
    """Construct an OpenAI client with replay-friendly defaults.

    Replay mode should not require live OpenAI credentials. If no API key was
    supplied and the environment has none, provide a dummy key only to satisfy
    OpenAI SDK client construction.
    """

    from openai import OpenAI

    selected_mode = mode if mode is not None else os.getenv("AGENTCASSETTE_MODE")
    if selected_mode == "replay" and "api_key" not in kwargs:
        kwargs["api_key"] = os.getenv("OPENAI_API_KEY", "agentcassette-offline")
    return OpenAI(**kwargs)
