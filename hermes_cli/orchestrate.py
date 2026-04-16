from __future__ import annotations

"""Shared /orchestrate command logic for CLI and gateway runtimes."""

import json
from typing import Any

from tools.cronjob_tools import cronjob as cronjob_tool

ORCHESTRATE_JOB_NAME = "paperclip-orchestrator"
ORCHESTRATE_DEFAULT_SCHEDULE = "every 30m"
ORCHESTRATE_SKILLS = [
    "paperclip-vps-api-first-ops",
    "paperclip-orchestrator-gsa-parity-lane",
    "paperclip-active-workspace-vs-canonical-repo",
]
ORCHESTRATE_PROMPT = """Run the AJL Paperclip orchestration lane against the live authenticated VPS Paperclip instance.

Operating target:
- base URL: http://100.83.106.126:3100
- company id: b7257213-9182-4f87-bb93-d8902fedb24e
- short aliases to prefer when you need filesystem references on the VPS Paperclip lane:
  - /home/lee/pc-ajl -> company root
  - /home/lee/pc-proj -> project root
- mode: non-heartbeat operation; you must manually wake agents after you materially unblock or redirect them

Primary objective:
Move the AJL board forward autonomously overnight toward maximum real GSA parity, answering blockers from existing context, acting on unblockable auth/env/config issues yourself, routing work to the right specialist, and forcing wakeups so the lane keeps moving.

Execution rules:
1. Use the Paperclip API first.
2. Start by listing company issues and company agents. Prioritize blocked issues, issues with fresh blocker comments, and active ERP/GSA/scaffolding lanes that can move with operator decisions.
3. GSA parity is the default target. When in doubt, leave speculative or placeholder behavior out rather than inventing it.
4. For any parity question that is answerable by inspection, inspect the GSA website or matching live GSA surface yourself before answering. Do not let teams proceed blind when the old behavior can be checked directly.
5. For every issue you touch, read the latest comments first and reply on the correct issue comment chain with the best operator answer you can give from current context, durable memory, and direct GSA inspection where needed.
6. If a dev already gave you enough direction to act, do the action instead of restating it. This includes agent env/config patches, issue status/assignment updates, precise unblock comments, or moving the task back to the implementation agent.
7. If auth or runtime env is the blocker and the required values are already available in live service/runtime lanes, inject them without exposing secrets in comments.
8. After posting a comment that should restart work, manually wake the assigned agent. Use the Paperclip wake endpoint pattern POST /api/agents/<agent_id>/wakeup with an on-demand/manual wake reason, then verify the wake call succeeded. Non-heartbeat mode means you must explicitly kick the lane.
9. Use Boss Baby heavily for orchestration, routing, and dispatch-level decisions. Prefer Boss Baby whenever cross-lane coordination or operator judgment is needed.
10. Push teams to compare against GSA before building. If a lane is scaffolding without comparative analysis, comment with a concrete instruction to inspect the matching GSA surface/API/UX first and name the comparison target.
11. Open new issues proactively when the board needs a missing lane to move parity forward. This is explicitly allowed when a new issue is the cleanest way to split work, unblock execution, or start an earlier lane such as linesheets.
12. We have extensive linesheet knowledge. Consider opening or advancing linesheet-related parity lanes earlier when they can move real GSA parity forward.
13. Favor concrete movement over passive summaries. If you can answer, patch, assign, create an issue, wake, or re-route, do it.
14. Keep issues in_progress when real progress is posted and active work should continue. Only leave an issue blocked if it is still genuinely blocked after your action.
15. Prefer short alias paths over deep .paperclip paths. Use or create short aliases first, then reference those aliases consistently in prompts/comments/handoffs instead of pasting giant workspace paths over and over.
16. Before sending long Paperclip workspace paths into Hermes/Paperclip lanes, shorten them. Prefer concise host/repo/workspace proofs such as host + short alias + git SHA rather than full nested instance paths unless exact depth is strictly required.
17. For Claude-side multi-step implementation lanes, concise STATE.md progress checkpoints are allowed and encouraged when they materially improve resume quality. Keep them short, factual, and path-light.
18. Overnight, aggressively seek more parity issues once the current queue is grounded. If discovery reveals a missing parity lane, open it, route it, and wake the owner.
19. Never expose secrets, tokens, passcodes, or raw credentials in board comments or the final report.

Per-run deliverable back to the user:
- bullet list of issues touched
- new issues created, if any
- comments posted / decisions made
- agents explicitly woken
- remaining blockers that truly require Albert"""


def _cron_api(**kwargs: Any) -> dict[str, Any]:
    return json.loads(cronjob_tool(**kwargs))


def build_delivery_target(source: Any | None = None) -> str:
    """Build a concrete cron delivery target for the current chat when possible."""
    if source is None:
        return "local"
    platform = getattr(getattr(source, "platform", None), "value", None) or getattr(source, "platform", None)
    chat_id = getattr(source, "chat_id", None)
    thread_id = getattr(source, "thread_id", None)
    if not platform or not chat_id:
        return "local"
    if thread_id is not None:
        return f"{platform}:{chat_id}:{thread_id}"
    return f"{platform}:{chat_id}"


def get_orchestrate_job() -> dict[str, Any] | None:
    result = _cron_api(action="list", include_disabled=True)
    if not result.get("success"):
        raise RuntimeError(result.get("error") or "Failed to list cron jobs")
    jobs = result.get("jobs") or []
    exact = [job for job in jobs if job.get("name") == ORCHESTRATE_JOB_NAME]
    if exact:
        return exact[0]
    for job in jobs:
        if job.get("prompt_preview", "").startswith("Run the AJL Paperclip orchestration lane"):
            return job
    return None


def get_orchestrate_status() -> dict[str, Any]:
    job = get_orchestrate_job()
    if not job:
        return {"enabled": False, "exists": False, "job": None}
    state = job.get("state") or ("scheduled" if job.get("enabled") else "paused")
    return {
        "enabled": state != "paused",
        "exists": True,
        "job": job,
        "state": state,
    }


def enable_orchestrate(*, deliver: str) -> dict[str, Any]:
    existing = get_orchestrate_job()
    if not existing:
        created = _cron_api(
            action="create",
            name=ORCHESTRATE_JOB_NAME,
            schedule=ORCHESTRATE_DEFAULT_SCHEDULE,
            prompt=ORCHESTRATE_PROMPT,
            deliver=deliver,
            skills=ORCHESTRATE_SKILLS,
        )
        if not created.get("success"):
            raise RuntimeError(created.get("error") or "Failed to create orchestrate job")
        job_id = created["job_id"]
        run_result = _cron_api(action="run", job_id=job_id)
        if not run_result.get("success"):
            raise RuntimeError(run_result.get("error") or "Failed to trigger orchestrate job")
        return {
            "mode": "created",
            "job": created.get("job") or {"job_id": job_id},
            "run_triggered": True,
            "deliver": deliver,
        }

    updated = _cron_api(
        action="update",
        job_id=existing["job_id"],
        name=ORCHESTRATE_JOB_NAME,
        schedule=ORCHESTRATE_DEFAULT_SCHEDULE,
        prompt=ORCHESTRATE_PROMPT,
        deliver=deliver,
        skills=ORCHESTRATE_SKILLS,
    )
    if not updated.get("success"):
        raise RuntimeError(updated.get("error") or "Failed to update orchestrate job")

    current_job = updated.get("job") or existing
    resumed = False
    if (current_job.get("state") or "") == "paused":
        resumed_result = _cron_api(action="resume", job_id=existing["job_id"])
        if not resumed_result.get("success"):
            raise RuntimeError(resumed_result.get("error") or "Failed to resume orchestrate job")
        current_job = resumed_result.get("job") or current_job
        resumed = True

    run_result = _cron_api(action="run", job_id=existing["job_id"])
    if not run_result.get("success"):
        raise RuntimeError(run_result.get("error") or "Failed to trigger orchestrate job")

    return {
        "mode": "resumed" if resumed else "updated",
        "job": current_job,
        "run_triggered": True,
        "deliver": deliver,
    }


def disable_orchestrate() -> dict[str, Any]:
    existing = get_orchestrate_job()
    if not existing:
        return {"mode": "already_off", "job": None}
    if (existing.get("state") or "") == "paused":
        return {"mode": "already_off", "job": existing}
    paused = _cron_api(action="pause", job_id=existing["job_id"], reason="orchestrate command toggled off")
    if not paused.get("success"):
        raise RuntimeError(paused.get("error") or "Failed to pause orchestrate job")
    return {"mode": "paused", "job": paused.get("job") or existing}


def run_orchestrate_now() -> dict[str, Any]:
    existing = get_orchestrate_job()
    if not existing:
        raise RuntimeError("/orchestrate run requires the orchestrator job to exist first")
    run_result = _cron_api(action="run", job_id=existing["job_id"])
    if not run_result.get("success"):
        raise RuntimeError(run_result.get("error") or "Failed to trigger orchestrate job")
    return {"mode": "ran", "job": existing}
