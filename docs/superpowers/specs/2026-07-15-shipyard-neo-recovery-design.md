# Shipyard Neo Recovery Design

## Goal

Restore the production Shipyard Neo warm pool and browser runtime while preserving the Synology-specific and session-isolation behavior currently carried by `bay-rhonin:0.3.0-synology7`.

## Baselines

The generic fix is developed from upstream `main` at `fc1f5f682ed02b6a758a3a77c55fe27cfa205d3e`. The production image is based on the released `v0.4.0` tag at `88b095f93d32b880f4238a45940aec6d4165e176` and receives the verified generic fix as a cherry-pick.

The production branch retains only deployment-specific changes:

1. Omit Docker `NanoCpus` when the configured CPU limit is zero.
2. Forward `X-SESSION-ID` from Bay to Ship.
3. Include the session ID in the Ship adapter pool key.
4. Preserve the existing Synology mounts, network, credentials, profile, proxy, and cargo configuration.

These changes must stay outside the upstream pull request.

## Generic Runtime Repair

### Pending warm sandboxes

Every scheduler cycle re-enqueues undeleted warm sandboxes whose `warm_state` is `NULL`. `WarmupQueue` already deduplicates queued and active sandbox IDs, so an active task receives no duplicate. After a task fails, the worker removes the ID from the dedup set; the next scheduler cycle can retry the same sandbox. `SandboxManager.ensure_running()` already resets failed multi-container sessions by creating the missing runtime again.

This behavior repairs the observed state where a warm sandbox references a `FAILED` session with no container ID and remains counted as `pending` forever.

### Multi-container health

A multi-container session is healthy only when every distinct expected runtime ID has a matching `RUNNING` instance. Docker profiles normally have one runtime ID per container. Kubernetes sidecar profiles store the same Pod ID for every logical container, so expected IDs are deduplicated before comparison.

Driver probe exceptions retain the existing conservative behavior and do not reset database state. A successful probe with a missing or stopped expected runtime marks the session stale and invokes the existing recovery behavior.

The same helper is used by warm-pool reconciliation and `SessionManager` so user sandboxes and warm sandboxes follow identical health rules.

## Official Changes Adopted

The v0.4.0 production base supplies the official Gull command that runs Uvicorn without `uv run`, preventing dependency synchronization during container startup. It also supplies the corrected `bay-` orphan-container prefix used by GC.

Ship and Gull images are explicitly refreshed to the v0.4.0 release artifacts before the Bay replacement. The production configuration may keep `if_not_present` after the image IDs are verified.

## Production Recovery

Before replacing Bay, copy the current SQLite database and configuration into a timestamped backup directory and record the current image IDs, container metadata, runtime image IDs, and database hash. Keep the current Bay image tag available.

Build and test the new Bay image in an isolated container using a temporary data directory and Docker network. After validation, replace only the `bay` Compose service. AstrBot, NapCat, plugins, and unrelated containers remain running.

The new Bay startup requeues the persisted failed warm sandbox. If graceful shutdown removes warm-pool rows, the scheduler creates a replacement. Both outcomes are acceptable when the resulting pool reaches `available=1`, `pending=0` and all expected Ship and Gull containers are running.

## Pull Requests

The Shipyard Neo upstream pull request contains only the periodic pending requeue, complete multi-runtime health check, diagnostics, and tests.

AstrBot PR #7779 remains open until a v0.4.0 sandbox is tested from creation through the first Shell call. If Bay READY reliably implies Shell availability, close #7779 with the live evidence and reference official AstrBot PR #7881. If a READY-to-Shell delay remains, update #7779 onto current upstream and retain the second-stage probe.

## Verification

Verification covers focused Bay unit tests, the full Bay unit suite, formatting checks, an isolated Docker smoke test, production health, warm-pool counters, Shell and Python commands, browser navigation and screenshot, session container membership, GC cleanup, AstrBot Dashboard health, and recent logs from the replacement interval.
