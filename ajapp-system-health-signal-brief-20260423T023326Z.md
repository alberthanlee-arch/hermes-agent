AJ App System Health signal brief
- verdict: P1 recurring product-truth defect, slightly worsened. Latest monitor, hourly audit, and defect registry all still prove the GSA Sync false-green family is live; this is not just monitor noise.
- product defect: System Health still presents GSA Sync as `green` / `Operational` while authoritative GSA truth is frozen at `last_success_at=2026-04-23T01:43:05.030493+00:00` with rising `lag_seconds` (`2561 -> 2572`, then browser fetch `2655`), `throughput_per_min=0`, and `active_last_60m=0`.
- product defect: incident synthesis is still incomplete. Latest overview/page show only `posture:database` / `Incidents 1 active` even though the registry re-proves the live GSA degradation signature and marks the missing `posture:gsa_sync` lane as recurring.
- monitoring blind spot: not the primary issue in the current evidence. Authenticated API and canonical browser parity are working again; direct `/static/system-health.html` entry and one transient `502` remain monitor-access noise, not the product-health conclusion.
- not proven: database amber is real and slightly worse (`rollback rate` moved into the `18.58% -> 18.60%` range), but root cause is still not proven from current System Health evidence.
- best next action: hard-stop GSA `green` / `Operational` scoring and force `posture:gsa_sync` whenever repeated authoritative probes show fixed `last_success_at` plus rising `lag_seconds` and collapsed activity, including the zero-queue stalled variant.

Sources used:
- /Users/lee/.hermes/profiles/lisa/cron/output/8c60c3fb69ce/2026-04-22_19-28-44.md
- /Users/lee/.hermes/profiles/lisa/cron/output/7c17df6d83e1/2026-04-22_19-13-20.md
- /Users/lee/.hermes/profiles/lisa/cron/output/322acfe5f12e/2026-04-22_19-16-47.md
- /Users/lee/.hermes/profiles/lisa/cron/output/89a8f3ef0f00/2026-04-22_18-31-19.md
