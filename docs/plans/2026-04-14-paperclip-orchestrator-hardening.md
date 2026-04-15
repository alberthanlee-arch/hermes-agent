# Paperclip Overnight Orchestrator Hardening Plan

> **For Hermes:** Use this to harden the overnight Paperclip orchestration lane so it produces visible morning deltas instead of repeated inspection loops.

**Goal:** Convert the AJL overnight orchestrator from a read-heavy audit loop into a mutation-first operator lane that either ships visible live change, proves exact live endpoint change, or exits with one precise human blocker.

**Architecture:** Keep the existing cron-driven Paperclip API-first loop, but add persistent per-run state, blocker classification, mutation requirements, and stricter completion criteria. The orchestrator should operate on deltas only, treat 401/404/502 differently, and require comment + status update + wakeup whenever live truth changes.

**Tech Stack:** Hermes cron jobs, Paperclip VPS API, browser-backed authenticated fetch for trusted-origin writes, Hermes session search/state, AJ App live endpoint probes.

---

## Failure pattern this plan fixes

Last night's lane proved too many things repeatedly without causing enough visible surface change.

Observed bad patterns:
- repeated login / issue listing / comment rereading
- stale blocker narratives surviving after live proof contradicted them
- insufficient issue mutation after proof
- weak distinction between operator-access and agent-self-serve access
- success criteria drifting toward "learned something" instead of "shipped something"

Required replacement behavior:
- delta-based orchestration
- explicit blocker taxonomy
- mandatory board mutation on truth change
- visible-change-first completion logic

---

## Task 1: Add orchestrator run-state ledger

**Objective:** Persist enough state between runs so the lane stops rediscovering the same board truth every 30 minutes.

**Files:**
- Modify: `hermes_cli/orchestrate.py`
- Create: `~/.hermes/cron/state/paperclip-orchestrator-state.json` (runtime state file path should be resolved via Hermes-home helpers in implementation)

**Required state fields:**
- `last_run_at`
- `last_issue_snapshot`
- `last_comment_seen_by_issue`
- `last_live_probe_by_issue`
- `last_mutation_by_issue`
- `last_wakeup_by_agent`
- `stale_blockers_retired`

**Acceptance criteria:**
- next run can tell which issues/comments changed since prior run
- next run can skip full rediscovery when nothing changed
- state survives cron invocations

---

## Task 2: Add blocker classification model

**Objective:** Force every touched issue into a precise blocker class so stale folklore cannot persist.

**Files:**
- Modify: `hermes_cli/orchestrate.py`
- Modify: any orchestrator prompt template/helpers used by `/orchestrate`

**Required classes:**
- `real_blocker`
- `stale_blocker`
- `operator_only_blocker`
- `deploy_gap`
- `proof_gap`
- `auth_gated_live`
- `upstream_runtime_failure`

**Rules:**
- `401 Missing or malformed token` => `auth_gated_live`
- `404` => `deploy_gap`
- `502` with upstream dependency failure => `upstream_runtime_failure`
- operator SSH works but agent lane SSH does not => `operator_only_blocker`
- old comment contradicted by new live proof => previous blocker becomes `stale_blocker`

**Acceptance criteria:**
- every touched issue gets a class in the run output
- comments written by the orchestrator use the class explicitly

---

## Task 3: Require mutation after changed truth

**Objective:** Prevent the lane from ending after proof gathering when the board truth changed.

**Files:**
- Modify: `hermes_cli/orchestrate.py`

**Hard rule:** if live truth changed and the issue was touched, the run must do all applicable actions before exit:
1. post issue comment
2. patch issue status if needed
3. wake assignee if the issue remains actionable

**Status rules:**
- keep active work `in_progress`
- move to `done` only when live proof satisfies the issue scope
- move to `blocked` only when the blocker is still current and precisely named
- never leave stale generic blocker language in place

**Acceptance criteria:**
- no run exits with "found new truth" but no board mutation unless the API write itself failed and the failure is recorded

---

## Task 4: Add delta-only issue selection

**Objective:** Cut repeated full-board inspection loops.

**Files:**
- Modify: `hermes_cli/orchestrate.py`

**Selection order:**
1. issues with new comments since last run
2. issues whose status changed since last run
3. issues whose last live probe is stale beyond a configurable threshold
4. at most one broad board sanity sweep every N runs

**Cap:**
- max deep-inspection issues per run should be bounded
- no repeated full reread of unchanged threads

**Acceptance criteria:**
- unchanged issues are skipped
- run logs show why each issue was selected

---

## Task 5: Separate operator-access truth from agent-access truth

**Objective:** Stop converting "agent cannot self-serve" into "nobody can proceed."

**Files:**
- Modify: `hermes_cli/orchestrate.py`
- Modify: orchestrator prompt text / issue-comment formatter

**Required language discipline:**
- explicitly distinguish:
  - operator can inspect/apply
  - agent can self-serve
  - public route is live
  - route exists but is auth-gated
  - runtime exists but has upstream failure

**Acceptance criteria:**
- comments never use blanket SSH blocker language when operator access is proven
- child issues can stay moving as operator-apply lanes even when self-serve SSH remains blocked

---

## Task 6: Add visible-delta completion criteria

**Objective:** Make the orchestrator optimize for morning-visible progress rather than abstract understanding.

**Files:**
- Modify: `hermes_cli/orchestrate.py`

**A run only counts as successful if at least one is true:**
- visible website change was deployed
- public/live endpoint changed and was proven
- new real artifact was created (for example a linesheet/PDF/build output)
- exact human blocker was reduced to one crisp missing action and posted

**Non-success outputs:**
- "reconfirmed existing truth"
- "read same comments again"
- "no-op because unchanged"

These can happen, but they should be labeled as maintenance/no-delta runs, not success runs.

**Acceptance criteria:**
- run summary contains `delta_type` and `delta_strength`
- examples:
  - `visible_ui_change`
  - `public_endpoint_change`
  - `artifact_created`
  - `operator_blocker_narrowed`
  - `no_material_delta`

---

## Task 7: Add wakeup dedupe and intent tracking

**Objective:** Prevent sloppy repeated wakes while preserving manual push behavior in non-heartbeat mode.

**Files:**
- Modify: `hermes_cli/orchestrate.py`

**Rules:**
- wake only after a real board mutation or new operator directive
- record last wake per agent + issue
- if same issue and same directive already woke that agent recently, skip duplicate wake
- if multiple issues map to one agent, batch rationale into a single wake when possible

**Acceptance criteria:**
- run logs show why a wake was sent or skipped
- no redundant wake storms

---

## Task 8: Add live-proof adapters for AJ App classes of issue

**Objective:** Standardize how the orchestrator proves route presence vs absence vs upstream failure.

**Files:**
- Modify: `hermes_cli/orchestrate.py`
- Optional helper: new probe helper module under `agent/` or `tools/` if needed by implementation

**Probe rules:**
- `200` => live success
- `401` => auth-gated route exists
- `404` => undeployed/absent route
- `502` => route exists but dependency failing

**Examples that should be codified:**
- AJ App customer detail/orders/invoices
- parity-health endpoints
- linesheet list/build

**Acceptance criteria:**
- probe results are normalized into structured truth, not hand-waved prose

---

## Task 9: Add stale-blocker retirement comments

**Objective:** Make the orchestrator actively retire false narratives once contradicted.

**Files:**
- Modify: `hermes_cli/orchestrate.py`

**Comment template requirements:**
- quote old blocker in plain language
- state current live proof
- say what is still blocked vs no longer blocked
- identify exact next action

**Example pattern:**
- old story: "SSH blocked all overnight work"
- new truth: operator SSH/apply works; self-serve agent SSH still blocked
- next action: operator-apply package or self-serve auth repair

**Acceptance criteria:**
- stale blocker retirement is explicit, not implied

---

## Task 10: Tighten final run summary schema

**Objective:** Make overnight audits immediately useful in the morning.

**Files:**
- Modify: `hermes_cli/orchestrate.py`
- Modify: any cron result formatter used for delivery

**Required summary fields:**
- `issues_touched`
- `comments_posted`
- `statuses_changed`
- `wakes_sent`
- `live_probes`
- `visible_deltas`
- `stale_blockers_retired`
- `remaining_real_blockers`
- `no_material_delta_reasons`

**Acceptance criteria:**
- morning audit can instantly answer:
  - what materially changed?
  - what was just inspection?
  - what is still blocked for real?

---

## Expected behavioral change after hardening

After this plan lands, the overnight lane should stop behaving like a cautious auditor and start behaving like a disciplined operator.

Desired morning outcomes:
- visible product delta
- or exact endpoint delta
- or exact artifact delta
- or one crisp remaining blocker with no folklore left alive

Undesired morning outcome:
- "a lot happened overnight but the website looks the same"
