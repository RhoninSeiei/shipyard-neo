# Shipyard Neo Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair failed warm-pool retries and partial multi-container health detection, migrate production to Shipyard Neo v0.4.0, and preserve deployment-specific behavior.

**Architecture:** A pure runtime-health helper supplies identical semantics to `SessionManager` and `WarmPoolScheduler`. The scheduler periodically re-enqueues pending warm sandboxes through the existing deduplicating queue. A separate production branch starts from v0.4.0 and adds the generic commit plus three private Bay changes.

**Tech Stack:** Python 3.12, SQLModel, asyncio, pytest, Docker Compose, Shipyard Neo Bay, Ship, and Gull.

## Global Constraints

Production-specific changes must not enter the upstream pull request. Production replacement is limited to Bay and sandbox runtime images. Existing AstrBot data, credentials, cargo storage, networks, proxy settings, and unrelated containers remain unchanged.

---

### Task 1: Complete multi-runtime health evaluation

**Files:**
- Create: `pkgs/bay/app/utils/runtime_health.py`
- Modify: `pkgs/bay/app/managers/session/session.py`
- Modify: `pkgs/bay/app/services/warm_pool/scheduler.py`
- Test: `pkgs/bay/tests/unit/test_runtime_health.py`
- Test: `pkgs/bay/tests/unit/warm_pool/test_warm_pool_manager.py`
- Test: `pkgs/bay/tests/unit/managers/test_session_manager.py`

**Interfaces:**
- Consumes: `RuntimeInstance.id`, `RuntimeInstance.state`, and persisted `Session.containers` dictionaries.
- Produces: `all_expected_runtimes_running(expected_containers, instances) -> bool`.

- [ ] **Step 1: Write failing helper and integration tests**

```python
def test_requires_every_distinct_expected_runtime_to_be_running():
    expected = [
        {"name": "ship", "container_id": "ship-id"},
        {"name": "browser", "container_id": "browser-id"},
    ]
    instances = [RuntimeInstance(id="ship-id", name="ship", labels={}, state="running")]
    assert all_expected_runtimes_running(expected, instances) is False


def test_accepts_one_running_k8s_pod_shared_by_logical_containers():
    expected = [
        {"name": "ship", "container_id": "pod-id"},
        {"name": "browser", "container_id": "pod-id"},
    ]
    instances = [RuntimeInstance(id="pod-id", name="pod-id", labels={}, state="running")]
    assert all_expected_runtimes_running(expected, instances) is True
```

- [ ] **Step 2: Run tests and confirm the missing helper or partial-runtime assertion fails**

Run: `uv run pytest -q pkgs/bay/tests/unit/test_runtime_health.py pkgs/bay/tests/unit/warm_pool/test_warm_pool_manager.py pkgs/bay/tests/unit/managers/test_session_manager.py`

- [ ] **Step 3: Implement the shared helper and use it in both probes**

```python
def all_expected_runtimes_running(expected_containers, instances):
    expected_ids = {item.get("container_id") for item in expected_containers}
    expected_ids.discard(None)
    if not expected_ids:
        return False
    running_ids = {instance.id for instance in instances if instance.state == "running"}
    return all(any(_runtime_ids_match(expected, actual) for actual in running_ids) for expected in expected_ids)
```

- [ ] **Step 4: Run focused tests and confirm they pass**

Run: `uv run pytest -q pkgs/bay/tests/unit/test_runtime_health.py pkgs/bay/tests/unit/warm_pool/test_warm_pool_manager.py pkgs/bay/tests/unit/managers/test_session_manager.py`

### Task 2: Periodically retry pending warm sandboxes

**Files:**
- Modify: `pkgs/bay/app/services/warm_pool/scheduler.py`
- Test: `pkgs/bay/tests/unit/warm_pool/test_warm_pool_manager.py`

**Interfaces:**
- Consumes: warm sandbox rows with `warm_state IS NULL` and `WarmupQueue.enqueue()`.
- Produces: one best-effort enqueue attempt per pending sandbox and scheduler cycle.

- [ ] **Step 1: Write a failing test for a failed pending session**

```python
session = Session(
    id="sess-failed",
    sandbox_id=sandbox.id,
    profile_id="browser-python",
    container_id=None,
    observed_state=SessionStatus.FAILED,
    desired_state=SessionStatus.RUNNING,
)
requeued = await scheduler._reconcile_profile_runtime_state("browser-python")
assert requeued == 1
assert queue.enqueued == [(sandbox.id, sandbox.owner)]
```

- [ ] **Step 2: Run the focused test and confirm `requeued == 0`**

Run: `uv run pytest -q pkgs/bay/tests/unit/warm_pool/test_warm_pool_manager.py -k pending_failed`

- [ ] **Step 3: Include pending rows in reconciliation and enqueue them through the existing queue**

Pending rows remain in `warm_state=None`; queue dedup controls active tasks. Available rows retain runtime probing and stale-state reset.

- [ ] **Step 4: Run all warm-pool unit tests**

Run: `uv run pytest -q pkgs/bay/tests/unit/warm_pool`

### Task 3: Validate and publish the generic change

**Files:**
- Modify only files from Tasks 1 and 2.

- [ ] **Step 1: Run Bay unit tests**

Run: `uv run pytest -q pkgs/bay/tests/unit`

- [ ] **Step 2: Run formatting and static checks**

Run: `uv run ruff format --check pkgs/bay/app pkgs/bay/tests`

Run: `uv run ruff check pkgs/bay/app pkgs/bay/tests`

- [ ] **Step 3: Commit and push the generic branch to the personal fork**

Commit message: `fix(bay): recover stalled warm pool runtimes`

- [ ] **Step 4: Open a Simplified Chinese pull request against `AstrBotDevs/shipyard-neo:main`**

The description states the two observed failure modes, behavior change, and test evidence. It excludes every production-specific change.

### Task 4: Build the production v0.4.0 image

**Files:**
- Modify on a private production branch: `pkgs/bay/app/drivers/docker/docker.py`
- Modify on a private production branch: `pkgs/bay/app/adapters/ship.py`
- Modify on a private production branch: `pkgs/bay/app/router/capability/capability.py`
- Add private tests matching each retained behavior.

- [ ] **Step 1: Extract the three production files and compare them with official v0.3.0 and v0.4.0**

- [ ] **Step 2: Add failing tests for zero `NanoCpus`, `X-SESSION-ID`, and session-scoped adapter keys**

- [ ] **Step 3: Port the smallest compatible changes and run the focused tests**

- [ ] **Step 4: Build a traceable image from v0.4.0 plus the generic commit**

Tag format: `bay-rhonin:0.4.0-local-20260715-<short-sha>`.

- [ ] **Step 5: Run an isolated Bay, Ship, and Gull smoke test without production data**

Confirm health, warm-pool creation, Shell, Python, browser startup, and complete multi-container membership.

### Task 5: Recover production and verify behavior

**Files:**
- Modify: `/volume1/docker/astrbot/compose.yaml` only for the Bay image tag when required.
- Preserve: `/volume1/docker/astrbot-private/shipyard_neo/bay_data` and `/volume1/docker/astrbot/data/shipyard_neo/bay_cargos`.

- [ ] **Step 1: Record image IDs, Compose service state, database hash, and free disk space**

- [ ] **Step 2: Create timestamped copies of Bay SQLite data and configuration**

- [ ] **Step 3: Pull the released v0.4.0 Ship and Gull artifacts and verify image metadata**

- [ ] **Step 4: Replace only the Bay Compose service with the tested private image**

- [ ] **Step 5: Verify `available=1`, `pending=0`, all expected runtimes running, and no repeated warmup failures**

- [ ] **Step 6: Execute Shell, Python, browser navigation, screenshot, and garbage-collection checks**

- [ ] **Step 7: Verify AstrBot, Dashboard, plugins, NapCat, mounts, networks, and recent logs remain healthy**

### Task 6: Resolve related pull requests

**Files:**
- No additional production files.

- [ ] **Step 1: Test the first Shell call immediately after v0.4.0 Bay reports READY**

- [ ] **Step 2: Keep and update AstrBot #7779 only when the READY-to-Shell delay remains**

- [ ] **Step 3: Close AstrBot #7779 with evidence when v0.4.0 and #7881 fully cover the symptom**

- [ ] **Step 4: Synchronize the personal Shipyard Neo fork and production branch**
