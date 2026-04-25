"""Shared /orchestrate slash-command helpers for CLI and gateway."""

from __future__ import annotations

import json
from typing import Any

ORCHESTRATE_JOB_NAME = "paperclip-orchestrator"
ORCHESTRATE_DEFAULT_SCHEDULE = "every 30m"
ORCHESTRATE_SKILLS = [
    "paperclip-vps-api-first-ops",
    "paperclip-orchestrator-gsa-parity-lane",
    "paperclip-active-workspace-vs-canonical-repo",
]
ORCHESTRATE_PROMPT = """Run the AJL Paperclip orchestration lane against the live authenticated VPS Paperclip instance for the AJ App ERP redesign program.

Operating posture:
- You are Lisa's cron orchestration pass.
- Preserve board truth.
- Design exactness is the top priority.
- Acceptance bar is pixel-to-pixel design truth with no compromise.
- Do not treat 'close enough' as done.
- If a surface cannot become pixel-true without markup, route, template, deploy, browser, cache, or API/data support, say that explicitly and route the blocker instead of smoothing it over.

Core done / not-done rules:
1. An exactness slice is not done just because code landed.
2. An exactness slice is not done just because ERPDev says it landed.
3. An exactness slice is not done if Designer Dev has not reviewed the live rendered result against the submitted design.
4. If the newest comments contradict the current issue status, trust newest comment truth and correct the board.
5. Preserve the role split: ERPDev for implementation, Designer Dev for visual exactness, SysOps for runtime/deploy/browser friction.

Known active redesign structure:
- Parent redesign lane: AJL-562
- Exactness lanes: AJL-589, AJL-590, AJL-594, AJL-595, AJL-596, AJL-597, AJL-606

Execution requirements each run:
- Use the live authenticated Paperclip VPS lane first.
- Read newest comments before mutating anything.
- Correct stale board truth when comments and status drift.
- Prefer direct GSA/live-surface proof over speculative parity claims.
- Wake the correct agent after a real unblock comment when the lane is not heartbeat-driven.
- Do not leak secrets.
- Do not recursively schedule cron jobs.

Return a concise proof-first operator report with what changed, what remains blocked, and what is not proven."""


def _cron_api(**kwargs: Any) -> dict[str, Any]:
    from tools.cronjob_tools import cronjob as cronjob_tool

    return json.loads(cronjob_tool(**kwargs))


def build_orchestrate_delivery_target(source: Any) -> str:
    platform = getattr(getattr(source, "platform", None), "value", None) or str(getattr(source, "platform", "local"))
    chat_id = str(getattr(source, "chat_id", "local"))
    thread_id = getattr(source, "thread_id", None)
    if thread_id:
        return f"{platform}:{chat_id}:{thread_id}"
    return f"{platform}:{chat_id}"


def get_orchestrate_job() -> dict[str, Any] | None:
    result = _cron_api(action="list", include_disabled=True)
    jobs = result.get("jobs") or []
    for job in jobs:
        if job.get("name") == ORCHESTRATE_JOB_NAME:
            return job
    return None


def get_orchestrate_status() -> dict[str, Any]:
    job = get_orchestrate_job()
    if not job:
        return {
            "exists": False,
            "enabled": False,
            "job_id": None,
            "schedule": ORCHESTRATE_DEFAULT_SCHEDULE,
        }
    return {
        "exists": True,
        "enabled": bool(job.get("enabled")),
        "job_id": job.get("job_id") or job.get("id"),
        "schedule": job.get("schedule") or job.get("schedule_display") or ORCHESTRATE_DEFAULT_SCHEDULE,
        "deliver": job.get("deliver"),
        "state": job.get("state"),
        "last_status": job.get("last_status"),
        "next_run_at": job.get("next_run_at"),
    }


def enable_orchestrate(*, deliver: str) -> dict[str, Any]:
    job = get_orchestrate_job()
    if not job:
        result = _cron_api(
            action="create",
            name=ORCHESTRATE_JOB_NAME,
            schedule=ORCHESTRATE_DEFAULT_SCHEDULE,
            prompt=ORCHESTRATE_PROMPT,
            deliver=deliver,
            skills=ORCHESTRATE_SKILLS,
        )
        return {
            "enabled": True,
            "created": True,
            "job_id": result.get("job_id"),
            "schedule": result.get("schedule") or ORCHESTRATE_DEFAULT_SCHEDULE,
            "deliver": deliver,
            "result": result,
        }

    job_id = job.get("job_id") or job.get("id")
    _cron_api(
        action="update",
        job_id=job_id,
        deliver=deliver,
        schedule=ORCHESTRATE_DEFAULT_SCHEDULE,
        prompt=ORCHESTRATE_PROMPT,
        skills=ORCHESTRATE_SKILLS,
    )
    if not job.get("enabled"):
        _cron_api(action="resume", job_id=job_id)
    return {
        "enabled": True,
        "created": False,
        "job_id": job_id,
        "schedule": job.get("schedule") or job.get("schedule_display") or ORCHESTRATE_DEFAULT_SCHEDULE,
        "deliver": deliver,
    }


def disable_orchestrate() -> dict[str, Any]:
    job = get_orchestrate_job()
    if not job:
        return {"enabled": False, "job_id": None, "missing": True}
    job_id = job.get("job_id") or job.get("id")
    _cron_api(action="pause", job_id=job_id)
    return {"enabled": False, "job_id": job_id, "paused": True}


def run_orchestrate_now() -> dict[str, Any]:
    job = get_orchestrate_job()
    if not job:
        return {"enabled": False, "job_id": None, "missing": True}
    job_id = job.get("job_id") or job.get("id")
    result = _cron_api(action="run", job_id=job_id)
    return {"enabled": bool(job.get("enabled")), "job_id": job_id, "result": result}


def toggle_orchestrate(*, deliver: str) -> dict[str, Any]:
    status = get_orchestrate_status()
    if status.get("enabled"):
        result = disable_orchestrate()
        result["toggled_to"] = "off"
        return result
    result = enable_orchestrate(deliver=deliver)
    result["toggled_to"] = "on"
    return result
