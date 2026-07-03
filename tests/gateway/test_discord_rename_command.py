"""Tests for Discord /rename command."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from gateway.config import Platform
from gateway.platforms.base import MessageEvent
from gateway.session import SessionSource


def _make_runner(session_db=None):
    from gateway.run import GatewayRunner
    runner = object.__new__(GatewayRunner)
    runner.adapters = {}
    if session_db is not None:
        from hermes_state import AsyncSessionDB
        session_db = AsyncSessionDB(session_db)
    runner._session_db = session_db
    entry = MagicMock()
    entry.session_id = "discord_session_123"
    entry.session_key = "discord:guild:thread"
    store = MagicMock()
    store.get_or_create_session.return_value = entry
    runner.session_store = store
    return runner


def _make_event(text="/rename New Thread", channel=None):
    source = SessionSource(
        platform=Platform.DISCORD,
        user_id="12345",
        user_name="Tester",
        chat_id="999",
        chat_name="Guild / #old-thread",
        chat_type="thread",
        thread_id="999",
    )
    raw = SimpleNamespace(channel=channel) if channel is not None else None
    return MessageEvent(text=text, source=source, raw_message=raw)


class _FakeThread:
    parent_id = 111
    def __init__(self):
        self.edit = AsyncMock()


@pytest.mark.asyncio
async def test_rename_updates_session_title_and_discord_thread(tmp_path):
    from hermes_state import SessionDB
    db = SessionDB(db_path=tmp_path / "state.db")
    db.create_session("discord_session_123", "discord")
    runner = _make_runner(session_db=db)
    thread = _FakeThread()

    result = await runner._handle_rename_command(_make_event(channel=thread))

    assert "Renamed this thread" in result
    assert db.get_session_title("discord_session_123") == "New Thread"
    thread.edit.assert_awaited_once_with(name="New Thread", reason="Requested via Hermes /rename")
    db.close()


@pytest.mark.asyncio
async def test_rename_without_arg_uses_existing_session_title(tmp_path):
    from hermes_state import SessionDB
    db = SessionDB(db_path=tmp_path / "state.db")
    db.create_session("discord_session_123", "discord")
    db.set_session_title("discord_session_123", "Existing Title")
    runner = _make_runner(session_db=db)
    thread = _FakeThread()

    result = await runner._handle_rename_command(_make_event(text="/rename", channel=thread))

    assert "Existing Title" in result
    thread.edit.assert_awaited_once_with(name="Existing Title", reason="Requested via Hermes /rename")
    db.close()


@pytest.mark.asyncio
async def test_rename_rejects_non_thread(tmp_path):
    from hermes_state import SessionDB
    db = SessionDB(db_path=tmp_path / "state.db")
    db.create_session("discord_session_123", "discord")
    runner = _make_runner(session_db=db)
    channel = SimpleNamespace(edit=AsyncMock())  # no parent_id, so not a thread

    result = await runner._handle_rename_command(_make_event(channel=channel))

    assert "inside an existing Discord thread" in result
    channel.edit.assert_not_awaited()
    db.close()


def test_rename_is_registered_gateway_command():
    from hermes_cli.commands import resolve_command
    cmd = resolve_command("rename")
    assert cmd is not None
    assert cmd.name == "rename"
    assert cmd.gateway_only is True
