"""Discord config-surface guardrails.

These tests protect against silent config drops where a documented/profile
``discord.*`` key is parsed from YAML but never reaches the adapter behavior.
"""

import os
from unittest.mock import patch

import pytest

from hermes_cli.config import DEFAULT_CONFIG
from plugins.platforms.discord.adapter import _apply_yaml_config


THREADING_CONFIG_TO_ENV = {
    "require_mention": "DISCORD_REQUIRE_MENTION",
    "thread_require_mention": "DISCORD_THREAD_REQUIRE_MENTION",
    "bots_require_inline_mention": "DISCORD_BOTS_REQUIRE_INLINE_MENTION",
    "free_response_channels": "DISCORD_FREE_RESPONSE_CHANNELS",
    "allowed_channels": "DISCORD_ALLOWED_CHANNELS",
    "auto_thread": "DISCORD_AUTO_THREAD",
    "auto_thread_free_response": "DISCORD_AUTO_THREAD_FREE_RESPONSE",
    "ignored_channels": "DISCORD_IGNORED_CHANNELS",
    "no_thread_channels": "DISCORD_NO_THREAD_CHANNELS",
    "history_backfill": "DISCORD_HISTORY_BACKFILL",
    "history_backfill_limit": "DISCORD_HISTORY_BACKFILL_LIMIT",
    "reply_to_mode": "DISCORD_REPLY_TO_MODE",
}


def test_default_config_exposes_critical_discord_threading_keys():
    """Setup/config UX must not omit adapter-supported threading controls."""
    discord_defaults = DEFAULT_CONFIG["discord"]
    for key in (
        "auto_thread",
        "auto_thread_free_response",
        "free_response_channels",
        "no_thread_channels",
        "ignored_channels",
        "allowed_channels",
    ):
        assert key in discord_defaults


@pytest.mark.parametrize("config_key,env_key", THREADING_CONFIG_TO_ENV.items())
def test_discord_yaml_bridge_sets_threading_env_when_env_unset(monkeypatch, config_key, env_key):
    """Each critical discord.* YAML key reaches its DISCORD_* read path."""
    for key in THREADING_CONFIG_TO_ENV.values():
        monkeypatch.delenv(key, raising=False)

    value = "111,222"
    if config_key in {"require_mention", "thread_require_mention", "bots_require_inline_mention", "auto_thread", "auto_thread_free_response", "history_backfill"}:
        value = True
    elif config_key == "history_backfill_limit":
        value = 7
    elif config_key == "reply_to_mode":
        value = "off"

    _apply_yaml_config({"discord": {config_key: value}}, {config_key: value})

    assert os.environ.get(env_key) == str(value).lower()


def test_discord_yaml_bridge_does_not_override_explicit_env(monkeypatch):
    """Operator env overrides remain visible and intentional, not silently replaced."""
    monkeypatch.setenv("DISCORD_AUTO_THREAD_FREE_RESPONSE", "false")

    _apply_yaml_config(
        {"discord": {"auto_thread_free_response": True}},
        {"auto_thread_free_response": True},
    )

    assert os.environ["DISCORD_AUTO_THREAD_FREE_RESPONSE"] == "false"


def test_discord_config_guard_has_coverage_for_adapter_threading_keys():
    """The guard list should mention every high-risk thread-routing bridge key."""
    adapter_text = open("plugins/platforms/discord/adapter.py", encoding="utf-8").read()
    for config_key, env_key in THREADING_CONFIG_TO_ENV.items():
        assert config_key in adapter_text
        assert env_key in adapter_text
