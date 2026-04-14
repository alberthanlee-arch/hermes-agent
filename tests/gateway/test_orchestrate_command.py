"""Tests for /orchestrate gateway slash command."""

from unittest.mock import MagicMock, patch

import pytest

from gateway.config import Platform
from gateway.platforms.base import MessageEvent
from gateway.session import SessionSource


def _make_event(text="/orchestrate", platform=Platform.DISCORD, user_id="12345", chat_id="67890", thread_id=None):
    source = SessionSource(
        platform=platform,
        user_id=user_id,
        chat_id=chat_id,
        thread_id=thread_id,
        user_name="testuser",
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
    async def test_status_when_off(self):
        runner = _make_runner()
        with patch("hermes_cli.orchestrate.get_orchestrate_status", return_value={"exists": False, "enabled": False, "job": None}):
            result = await runner._handle_orchestrate_command(_make_event("/orchestrate status"))
        assert "is off" in result
        assert "orchestrate on" in result

    @pytest.mark.asyncio
    async def test_on_uses_current_chat_delivery_target(self):
        runner = _make_runner()
        with patch("hermes_cli.orchestrate.get_orchestrate_status", return_value={"exists": False, "enabled": False, "job": None}), \
             patch("hermes_cli.orchestrate.enable_orchestrate", return_value={"mode": "created", "job": {"job_id": "job123"}, "run_triggered": True, "deliver": "discord:67890"}) as enable_mock:
            result = await runner._handle_orchestrate_command(_make_event("/orchestrate on", platform=Platform.DISCORD, chat_id="67890"))
        enable_mock.assert_called_once_with(deliver="discord:67890")
        assert "created and triggered now" in result
        assert "discord:67890" in result
        assert "job123" in result

    @pytest.mark.asyncio
    async def test_on_uses_thread_delivery_target(self):
        runner = _make_runner()
        with patch("hermes_cli.orchestrate.get_orchestrate_status", return_value={"exists": False, "enabled": False, "job": None}), \
             patch("hermes_cli.orchestrate.enable_orchestrate", return_value={"mode": "created", "job": {"job_id": "job123"}, "run_triggered": True, "deliver": "discord:67890:thread42"}) as enable_mock:
            result = await runner._handle_orchestrate_command(_make_event("/orchestrate on", platform=Platform.DISCORD, chat_id="67890", thread_id="thread42"))
        enable_mock.assert_called_once_with(deliver="discord:67890:thread42")
        assert "discord:67890:thread42" in result

    @pytest.mark.asyncio
    async def test_off_pauses_existing_job(self):
        runner = _make_runner()
        with patch("hermes_cli.orchestrate.disable_orchestrate", return_value={"mode": "paused", "job": {"job_id": "job123"}}):
            result = await runner._handle_orchestrate_command(_make_event("/orchestrate off"))
        assert "Paused" in result
        assert "job123" in result

    @pytest.mark.asyncio
    async def test_invalid_subcommand_shows_usage(self):
        runner = _make_runner()
        result = await runner._handle_orchestrate_command(_make_event("/orchestrate nonsense"))
        assert result == "Usage: /orchestrate [on|off|status|run|toggle]"
