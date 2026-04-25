from hermes_cli.orchestrate import get_orchestrate_status


def test_status_finds_paused_job(monkeypatch):
    monkeypatch.setattr(
        "hermes_cli.orchestrate._cron_api",
        lambda **kwargs: {
            "jobs": [
                {
                    "name": "paperclip-orchestrator",
                    "job_id": "job123",
                    "enabled": False,
                    "state": "paused",
                    "schedule": "every 30m",
                    "deliver": "discord:chan",
                }
            ]
        },
    )

    status = get_orchestrate_status()

    assert status["exists"] is True
    assert status["enabled"] is False
    assert status["job_id"] == "job123"
    assert status["state"] == "paused"
