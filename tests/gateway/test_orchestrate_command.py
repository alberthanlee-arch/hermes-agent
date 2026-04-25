"""Tests for /orchestrate gateway slash command."""

from unittest.mock import MagicMock

import pytest

from gateway.config import Platform
from gateway.platforms.base import MessageEvent
from gateway.session import SessionSource


def _make_event(
    text="/orchestrate",
    platform=Platform.TELEGRAM,
    user_id="12345",
    chat_id="67890",
    thread_id=None,
):
    source = SessionSource(
        platform=platform,
        user_id=user_id,
        chat_id=chat_id,
        user_name="testuser",
        thread_id=thread_id,
    )
    return MessageEvent(text=text, source=source)


def _make_runner():
    from gateway.run import GatewayRunner

    runner = object.__new__(GatewayRunner)
    runner.adapters = {}
    runner._voice_mode = {}
    runner._session_db = None
    runner._reasoning_config = None
    runner._provider_routing = {}
    runner._fallback_model = None
    runner._running_agents = {}
    runner._background_tasks = set()
    runner.session_store = MagicMock()

    from gateway.hooks import HookRegistry

    runner.hooks = HookRegistry()
    return runner


class TestHandleOrchestrateCommand:
    @pytest.mark.asyncio
    async def test_status_when_disabled(self, monkeypatch):
        runner = _make_runner()
        event = _make_event(text="/orchestrate status")

        monkeypatch.setattr(
            "gateway.run.get_orchestrate_status",
            lambda: {"enabled": False, "job_id": None, "schedule": "every 30m"},
        )

        result = await runner._handle_orchestrate_command(event)
        assert "off" in result.lower()
        assert "every 30m" in result

    @pytest.mark.asyncio
    async def test_on_uses_chat_delivery_target(self, monkeypatch):
        runner = _make_runner()
        event = _make_event(text="/orchestrate on", platform=Platform.DISCORD, chat_id="chan-1")

        monkeypatch.setattr("gateway.run.build_orchestrate_delivery_target", lambda source: "discord:chan-1")
        captured = {}

        def _enable(*, deliver):
            captured["deliver"] = deliver
            return {"enabled": True, "job_id": "job123", "created": True, "schedule": "every 30m"}

        monkeypatch.setattr("gateway.run.enable_orchestrate", _enable)

        result = await runner._handle_orchestrate_command(event)
        assert captured["deliver"] == "discord:chan-1"
        assert "on" in result.lower()
        assert "job123" in result

    @pytest.mark.asyncio
    async def test_on_includes_thread_id(self, monkeypatch):
        runner = _make_runner()
        event = _make_event(
            text="/orchestrate on",
            platform=Platform.DISCORD,
            chat_id="chan-1",
            thread_id="thread-9",
        )

        monkeypatch.setattr(
            "gateway.run.build_orchestrate_delivery_target",
            lambda source: "discord:chan-1:thread-9",
        )
        captured = {}

        def _enable(*, deliver):
            captured["deliver"] = deliver
            return {"enabled": True, "job_id": "job123", "created": False, "schedule": "every 30m"}

        monkeypatch.setattr("gateway.run.enable_orchestrate", _enable)

        result = await runner._handle_orchestrate_command(event)
        assert captured["deliver"] == "discord:chan-1:thread-9"
        assert "on" in result.lower()

    @pytest.mark.asyncio
    async def test_off_pauses_existing_job(self, monkeypatch):
        runner = _make_runner()
        event = _make_event(text="/orchestrate off")

        monkeypatch.setattr(
            "gateway.run.disable_orchestrate",
            lambda: {"enabled": False, "job_id": "job123", "paused": True},
        )

        result = await runner._handle_orchestrate_command(event)
        assert "off" in result.lower()
        assert "job123" in result

    @pytest.mark.asyncio
    async def test_invalid_subcommand_shows_usage(self):
        runner = _make_runner()
        event = _make_event(text="/orchestrate banana")

        result = await runner._handle_orchestrate_command(event)
        assert "usage" in result.lower()
        assert "/orchestrate" in result
