#!/usr/bin/env python3
"""Offline contrastive milestone reflection for Tabilet Memory Bank: propose, probe, then compose a proposal."""
from __future__ import annotations

import argparse
import contextlib
import datetime
import http.client
import itertools
import json
import math
import os
import pathlib
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any

import tabilet_audit as audit

TOOLKIT_INTERFACE = 4
DEFAULT_PROPOSAL_PATH = "tabilet/memory-bank/suggested-harness-update.md"
MAX_DOWNSTREAM = 3
SLOW_RUN_SEC = 120
# Reflection may spend at most this share of the milestone's recorded wall time; below the
# minimum the model is skipped rather than started and abandoned.
DEFAULT_BUDGET_PERCENT = 10.0
MODEL_TIMEOUT_CAP_SEC = 120
MIN_MODEL_BUDGET_SEC = 15
# A milestone shorter than this gets no model call at the default budget share.
MIN_MODEL_MILESTONE_SEC = round(MIN_MODEL_BUDGET_SEC * 100 / DEFAULT_BUDGET_PERCENT)
CLI_BACKENDS = ("claude", "gemini", "codex")
REST_KEYS = {"claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}


class BudgetExceeded(audit.AuditError):
    """The model call could not finish inside the reflection time budget."""

PROMPT_TEMPLATE = """You are the Tabilet Milestone Reflector for Tabilet Memory Bank.
Analyze the following execution telemetry from Milestone {milestone_id} in {project_root}.

--- 1. CONTRASTIVE TELEMETRY ---
A. Short completed runs with a completed task observed in one segment:
{contrastive_fast_runs}

B. Long, open, uncertain or non-completed runs:
{friction_runs}

C. Task labels observed across multiple run segments:
{multi_attempt_tasks}

D. Observed turns and bounded message excerpts (capture mode: {capture_status}):
{turn_efficiency_and_traces}

E. Downstream Milestones (Gate: {downstream_gate}):
{downstream_milestones}

F. Recorded timing:
{timing}

--- 2. CURRENT HARNESS STATE ---
Current `tech-stack.md`:
{current_tech_stack_md}

Current `lessons.md`:
{current_lessons_md}
--------------------------------

YOUR TASK:
1. CONTRAST: Compare observed outcomes and turn patterns in 1A–1C. Keep causes unknown without direct evidence. Segment counts do not establish retries or success. Open runs may still be progressing. Do not attribute a shared run's outcome to a particular task or milestone without matching evidence.
2. PROPOSE: Formulate concise, additive updates to `tabilet/memory-bank/tech-stack.md` and `tabilet/memory-bank/lessons.md`.
3. PROBE COMMAND EXTRACTION: If you propose any new or modified shell/test verification command for `tech-stack.md`, list the exact runnable shell command inside a fenced ```probe-commands``` block (one command per line) so the harness can dry-run and verify it before composing the final proposal.
4. DOWNSTREAM: Only when the gate in 1E is open, and only for a milestone listed there, propose a
   concrete amendment (a narrower verification command, a split row, a missing prerequisite, a
   redundant step). Skip any finding already covered by the milestone's own text or by `lessons.md`.
   Name the milestone, cite the run or task evidence from section 1, and state the exact change.
   If the gate is closed or nothing is both new and evidenced, write exactly `No downstream changes.`
5. STRICT SAFETY CONSTRAINT: You must NOT modify, weaken, or remove any authorization blocks, security gates, review iteration limits, or verification attempt limits.

OUTPUT FORMAT:
Return ONLY a Markdown document containing:
- ## Contrastive Diagnosis (compare available observations and identify missing evidence)
- ## Probe Commands (fenced `probe-commands` block with fast verification commands to dry-run, or empty if none)
- ## Proposed Edits to tech-stack.md (Unified Diff)
- ## Proposed Entry for lessons.md (Standard Tabilet Lesson Schema)
- ## Proposed Downstream Amendments (per-milestone items with evidence, or `No downstream changes.`)
"""


def resolve_project_db(project_path: str | pathlib.Path = ".") -> tuple[pathlib.Path, pathlib.Path]:
    """Return the checkout whose memory bank is read and the shared audit.sqlite3 path.

    Linked worktrees share the owner's database, but their own Markdown stays authoritative,
    so the returned root is the directory named, never the owner's checkout.
    """
    root = pathlib.Path(project_path or ".").expanduser().resolve()
    if not root.is_dir():
        raise audit.AuditError("project must be an existing directory")
    return root, audit.default_database_path(project_root=root)


def get_readonly_connection(db_path: pathlib.Path) -> sqlite3.Connection:
    """Open audit.sqlite3 strictly read-only with WAL busy_timeout protection."""
    if not db_path.is_file():
        raise audit.AuditError(f"audit database not found at {db_path}; enable auditing first via 'tabilet-audit audit enable .'")
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


def truncate_middle(text: str | None, head: int = 400, tail: int = 800) -> str:
    """Bound token usage on large tool outputs by keeping head and tail."""
    if not text:
        return ""
    if len(text) <= head + tail:
        return text
    omitted = len(text) - (head + tail)
    return f"{text[:head]}\n... [truncated {omitted} chars] ...\n{text[-tail:]}"


def _run_signal(run: dict[str, Any]) -> str | None:
    """Use the same eligibility rule for lookup and for selecting its visible evidence."""
    result, seconds = run["result"], run["duration_sec"]
    if result in ("failed", "blocked") and run["attribution"] == "scoped":
        return f"run {run['run_id']} ended {result}"
    if seconds is not None and seconds > SLOW_RUN_SEC:
        state = "open run" if run["open"] else "run"
        return f"{state} {run['run_id']} covered {seconds}s (over {SLOW_RUN_SEC}s)"
    return None


def significance_reasons(friction_runs: list[dict[str, Any]], multi_attempts: list[dict[str, Any]]) -> list[str]:
    """Deterministic gate: what happened that is worth carrying forward to later milestones."""
    reasons = [reason for run in friction_runs if (reason := _run_signal(run))]
    for task in multi_attempts:
        reasons.append(f"task label `{task['task_label']}` observed in {task['segment_count']} segments")
    return reasons[:8]


def suggested_downstream(project_root: pathlib.Path, finished: str | None) -> list[str]:
    """Downstream milestone IDs for the finished one, as listed in suggested.txt (a hint, not truth)."""
    path = project_root / "tabilet" / "memory-bank" / "suggested.txt"
    if not finished or not path.is_file():
        return []
    from tabilet_index import parser
    status_id_re = re.compile(r"\b" + parser().MILESTONE_ID + r"\b")
    text = path.read_text(encoding="utf-8", errors="replace")
    found: list[str] = []
    block = re.search(r"^DOWNSTREAM_IMPACTS:[ \t]*(.*)\n?((?:[ \t]*\S.*\n?)*)", text, re.M)
    if block and block.group(1).strip().lower() == "none":
        return []  # an explicit declaration of no impacts; STATUS_ORDER is not a substitute
    for line in ([block.group(1), *block.group(2).splitlines()] if block else []):
        source, arrow, targets = line.partition("->")
        if arrow and source.strip() == finished:
            found += status_id_re.findall(targets)
    if not found:
        order = re.search(r"^STATUS_ORDER:[ \t]*(\S.*|\n[ \t]*\S.*)$", text, re.M)
        ids = status_id_re.findall(order.group(1)) if order else []
        if finished in ids:
            found = ids[ids.index(finished) + 1:]
    return list(dict.fromkeys(found))[:MAX_DOWNSTREAM]


def milestone_spec(project_root: pathlib.Path, ident: str) -> str:
    path = project_root / "tabilet" / "memory-bank" / "milestone.md"
    if '-' in ident:
        path = path.parent / f'amend-{ident}.md'
    if not path.is_file():
        return ""
    match = re.search(rf"^##[ \t]+{re.escape(ident)}\b.*?(?=^##[ \t]|\Z)", path.read_text(encoding="utf-8", errors="replace"), re.M | re.S)
    return match.group(0).strip() if match else ""


def downstream_context(project_root: pathlib.Path, finished: str | None) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Check each suggested downstream milestone against the live files; keep only open ones."""
    included: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    runner = None
    for ident in suggested_downstream(project_root, finished):
        # Options remain outside routine reflection; parent-close selection is
        # the interactive owner's separate decision.
        filename = f'amend-{ident}.md' if '-' in ident else f'status-{ident}.md'
        status_file = project_root / "tabilet" / "memory-bank" / filename
        if not status_file.is_file():
            skipped.append({"id": ident, "reason": "no active status file (missing or retired)"})
            continue
        try:
            if runner is None:
                import tabilet_index
                runner = tabilet_index.parser()
            rows = runner.status_rows(status_file.read_text(encoding="utf-8", errors="replace"))
            open_rows = [r for r in rows if r["state"] in runner.ACTIONABLE_STATES]
        except Exception as exc:
            skipped.append({"id": ident, "reason": f"status file could not be read ({type(exc).__name__})"})
            continue
        if not open_rows:
            skipped.append({"id": ident, "reason": "no pending or in-progress rows"})
            continue
        included.append({
            "id": ident,
            "spec": truncate_middle(milestone_spec(project_root, ident) or "(no specification found in milestone.md)", 1200, 1200),
            "open_rows": [{"item": r["item"], "state": r["state"]} for r in open_rows[:12]],
        })
    return included, skipped


def model_budget_sec(wall_sec: float, percent: float) -> float:
    """Time the model call may take: a share of the milestone's recorded wall time, capped."""
    return min(float(MODEL_TIMEOUT_CAP_SEC), max(0.0, wall_sec) * percent / 100.0)


def _bounds(start, end):
    """Use the audit reader's precision for both classification and budgeting."""
    try:
        start = datetime.datetime.fromisoformat(audit.time_bound(start))
        end = datetime.datetime.fromisoformat(audit.time_bound(end))
    except audit.AuditValidationError:
        return None
    return (start, end) if start <= end else None


def run_wall_time(conn: sqlite3.Connection, milestone: str | None,
                  cutoff: str | None = None) -> tuple[int, int, float]:
    """Return matching runs, runs with usable bounds, and seconds covered by their union."""
    cutoff = cutoff or audit.utc_now()
    rows = conn.execute(f"""
        SELECT started_at, CASE WHEN result IS NULL AND completed_at IS NULL
                                THEN :cutoff ELSE completed_at END
        FROM runs WHERE run_id IN (
            SELECT run_id FROM events WHERE :m IS NULL OR milestone_id = :m
        ) ORDER BY {audit.time_key("started_at")}
    """, {"m": milestone, "cutoff": cutoff})
    count = timed = 0
    covered = datetime.timedelta()
    latest = None
    for start, end in rows:
        count += 1
        bounds = _bounds(start, end)
        if bounds is None:
            continue
        start, end = bounds
        # Zero-length and fully overlapped runs still have usable timestamps.
        timed += 1
        if latest is not None:
            start = max(start, latest)
        if end > start:
            covered += end - start
            latest = end
    return count, timed, covered.total_seconds()


def verification_timing(conn: sqlite3.Connection, milestone: str | None) -> dict[str, Any]:
    """Summarize directly attributed durations without copying command text into the prompt."""
    rows = conn.execute("""
        SELECT details_json FROM events
        WHERE event_type = 'verification_observed' AND (:m IS NULL OR milestone_id = :m)
    """, {"m": milestone})
    count = timed = 0
    total = 0.0
    for (raw,) in rows:
        count += 1
        try:
            details = json.loads(raw)
        except (ValueError, TypeError):
            continue
        if not isinstance(details, dict):
            continue
        values = [details[k] for k in ("duration_sec", "duration_seconds") if k in details]
        if not values or any(type(v) not in (int, float) or not 0 <= v <= sys.float_info.max
                             or v != values[0] for v in values):
            continue
        timed += 1
        total += values[0]
    # Overflow invalidates the aggregate, not the individual observations.
    seconds = round(total, 6) if timed and math.isfinite(total) else None
    return {"events": count, "timed_events": timed, "reported_duration_sum_sec": seconds}


def timing_summary(telemetry: dict[str, Any]) -> str:
    verification = telemetry["verification_timing"]
    timed, runs = telemetry["timed_runs"], telemetry["total_runs_analyzed"]
    wall = f"{telemetry['milestone_wall_sec']}s" if timed else "unknown"
    if timed < runs:
        wall += f" ({timed} of {runs} runs timed)"
    seconds = verification["reported_duration_sum_sec"]
    duration = f"{seconds}s" if seconds is not None else "unknown"
    if seconds is None and verification["timed_events"]:
        duration += " (overflow)"
    return (f"Run wall time is {wall}. Verification durations total {duration} across "
            f"{verification['timed_events']} of {verification['events']} observations. "
            "They can overlap and add no time to the budget. Review time, per-package costs "
            "and cache hits remain unknown without separate evidence.")


_TERMINAL_RESULTS = {"run_failed": "failed", "run_blocked": "blocked", "run_interrupted": "interrupted"}


def _terminal_evidence(events, milestone, shared, result):
    """Prefer a matching explicit terminal over a generic finish or an unscoped detail."""
    best = None
    conflict = False
    for event in events:
        kind = event["event_type"]
        if kind not in _TERMINAL_RESULTS and kind != "run_finished":
            continue
        subject = event["milestone_id"]
        if (not subject and shared) or (milestone and subject and subject != milestone):
            continue
        try:
            details = json.loads(event["terminal_details"])
        except (ValueError, TypeError):
            details = {}
        if not isinstance(details, dict):
            details = {}
        outcome = _TERMINAL_RESULTS.get(kind)
        if any(value is not None and value != result for value in (outcome, details.get("result"))):
            conflict = True
            continue
        priority = (kind in _TERMINAL_RESULTS, bool(subject))
        if best is None or priority >= best[0]:
            best = priority, event, details
    return (best[1], best[2], conflict) if best else (None, {}, conflict)


def _run_evidence(events: list[sqlite3.Row], milestone: str | None, cutoff: str) -> dict[str, Any]:
    """An event illustrates a run. Only its recorded outcome establishes how it ended."""
    run = events[0]
    shared = len({e["milestone_id"] for e in events if e["milestone_id"]}) > 1
    scoped = [e for e in events if milestone is None or e["milestone_id"] == milestone]
    result = run["result"]
    is_open = run["completed_at"] is None and result is None
    end = cutoff if is_open else run["completed_at"]
    bounds = _bounds(run["started_at"], end)
    duration = (bounds[1] - bounds[0]).total_seconds() if bounds else None

    event, details, conflict = _terminal_evidence(events, milestone, shared, result)
    attribution = "shared" if shared else "scoped"
    if conflict or ((run["completed_at"] is None) != (result is None)):
        attribution, details = "uncertain", {}
    elif event and event["event_type"] in _TERMINAL_RESULTS:
        # _terminal_evidence already excluded sibling and ambiguous terminals.
        attribution = "scoped"
    terminal_mid = event["milestone_id"] if event else None
    context = scoped
    if shared and milestone is None and terminal_mid:
        context = [e for e in scoped if e["milestone_id"] == terminal_mid]
    label = next((e["task_label"] for e in reversed(context) if e["task_label"]), None)
    if event and event["task_label"] and (milestone is None or terminal_mid == milestone):
        label = event["task_label"]
    state = next((e["new_state"] for e in reversed(context)
                  if e["task_label"] == label and e["new_state"]), None)
    reason = exit_code = None
    if event and event["event_type"] in _TERMINAL_RESULTS and attribution == "scoped":
        reason = details.get("reason") or details.get("summary")
        exit_code = details.get("exit_code")
    last = scoped[-1]
    return {
        "run_id": run["run_id"], "operation": run["operation"], "git_head": run["git_head"],
        "result": None if is_open else (result or "unknown"),
        "duration_sec": duration, "open": is_open, "shared_run": shared, "attribution": attribution,
        "last_observed_at": last["occurred_at"] or last["recorded_at"],
        "task_label": label or "N/A", "terminal_event_type": event["event_type"] if event else "N/A",
        "terminal_milestone_id": terminal_mid,
        "final_task_state": state or "N/A", "exit_code": exit_code,
        "failure_reason": reason[:600] if isinstance(reason, str) and reason.strip() else None,
    }


def _task_paths(conn, milestone):
    """Resolve aliases across the snapshot before assigning any task to a segment."""
    from tabilet_index import STATUS

    paths = {}
    for mid, label, raw in conn.execute("""
        SELECT DISTINCT milestone_id, task_label, status_path FROM events
        WHERE task_label IS NOT NULL AND (:m IS NULL OR milestone_id = :m)
    """, {"m": milestone}):
        aliases = paths.setdefault((mid, label), {})
        path = raw or None
        if path:
            parent, _, name = path.rpartition("/")
            if parent == "tabilet/docs/history" and STATUS.fullmatch(name):
                path = "tabilet/memory-bank/" + name
        aliases[raw] = path

    ambiguous = set()
    for task, aliases in paths.items():
        # Preserve a bare filename when it is the only spelling in the record.
        known = set(aliases.values()) - {None}
        for name in known.copy():
            active = "tabilet/memory-bank/" + name
            if active in known and STATUS.fullmatch(name):
                aliases[name] = active
                known.remove(name)
        if None in aliases.values():
            if len(known) > 1:
                ambiguous.add(task)
            elif known:
                path, = known
                for raw in (None, ""):
                    if raw in aliases:
                        aliases[raw] = path
    return paths, ambiguous


def _classify_runs(conn, milestone, cutoff):
    """Classify the full population before limiting any examples or gate reasons."""
    paths, ambiguous = _task_paths(conn, milestone)
    rows = conn.execute("""
        SELECT r.run_id, r.operation, r.git_head, r.result, r.started_at, r.completed_at,
               e.milestone_id, e.status_path, e.task_label, e.event_type, e.new_state,
               e.occurred_at, e.recorded_at, substr(e.verification_json, 1, 500) AS verification_json,
               CASE WHEN e.event_type IN ('run_finished','run_failed','run_blocked','run_interrupted')
                    THEN e.details_json END AS terminal_details
        FROM runs r JOIN events e ON e.run_id = r.run_id
        WHERE :m IS NULL OR r.run_id IN (SELECT run_id FROM events WHERE milestone_id = :m)
        ORDER BY r.run_id, e.sequence
    """, {"m": milestone})
    friction, completions, segments = [], {}, {}
    for rid, group in itertools.groupby(rows, key=lambda row: row["run_id"]):
        events = list(group)
        run = _run_evidence(events, milestone, cutoff)
        duration = run["duration_sec"]
        completed = run["result"] == "completed" and run["attribution"] != "uncertain"
        if not completed or (duration is not None and duration > SLOW_RUN_SEC):
            friction.append(run)
        short = (completed and duration is not None and duration <= SLOW_RUN_SEC
                 and (milestone is None or not run["shared_run"]))
        for e in events:
            if not e["task_label"] or (milestone is not None and e["milestone_id"] != milestone):
                continue
            task = (e["milestone_id"], e["task_label"])
            path = paths[task][e["status_path"]]
            if task in ambiguous and path is None:
                continue
            key = (*task, path)
            segments.setdefault(key, {})[rid] = run
            if short and task not in ambiguous and e["event_type"] == "task_transition":
                # Rows arrive in recorder sequence, even when timestamps tie.
                if e["new_state"] == "completed":
                    completions[key] = e["verification_json"] or ""
                else:
                    completions.pop(key, None)

    fast, repeated = {}, []
    for key, runs in segments.items():
        mid, label, path = key
        scope = {"milestone_id": mid, "status_path": path, "task_label": label}
        if len(runs) > 1:
            durations = [r["duration_sec"] for r in runs.values() if r["duration_sec"] is not None]
            outcomes = sorted({r["result"] or "open" for r in runs.values()})
            longest = max(durations, default=None)
            repeated.append({**scope, "segment_count": len(runs), "attempt_count": len(runs),
                             "shared_segments": sum(r["shared_run"] for r in runs.values()),
                             "observed_outcomes": ",".join(outcomes), "max_segment_duration_sec": longest,
                             "max_attempt_duration_sec": longest})
        elif key in completions:
            run, = runs.values()
            row = fast.setdefault(run["run_id"], {"run_id": run["run_id"], "duration_sec": run["duration_sec"],
                                                  "shared_run": run["shared_run"], "tasks": []})
            row["tasks"].append(scope)

    for row in fast.values():
        row["tasks"].sort(key=lambda t: (t["milestone_id"] or "", t["status_path"] or "", t["task_label"]))
        # Retain the first task's legacy fields, but count time only once per run.
        row.update(row["tasks"][0])
        row["verification_json"] = completions[(row["milestone_id"], row["task_label"], row["status_path"])]
    friction.sort(key=lambda r: (_run_signal(r) is None, r["duration_sec"] is None,
                                 -(r["duration_sec"] or 0), r["run_id"]))
    repeated.sort(key=lambda r: (-r["segment_count"], r["milestone_id"] or "",
                                 r["status_path"] or "", r["task_label"]))
    return friction, sorted(fast.values(), key=lambda r: (r["duration_sec"], r["run_id"])), repeated


def extract_telemetry(project_path: str | pathlib.Path = ".", milestone_id: str | None = None) -> dict[str, Any]:
    """Read one consistent snapshot, then consult the requested checkout's documents."""
    project_root, db_path = resolve_project_db(project_path)
    conn = get_readonly_connection(db_path)
    with contextlib.closing(conn):
        conn.execute("BEGIN")
        # A deferred transaction acquires its snapshot on the first read.
        conn.execute("SELECT 1 FROM runs LIMIT 1").fetchone()
        cutoff = audit.utc_now()
        friction, fast, repeated = _classify_runs(conn, milestone_id, cutoff)
        reasons = significance_reasons(friction, repeated)
        totals = {"friction_runs": len(friction), "contrastive_fast_baselines": len(fast),
                  "multi_attempts": len(repeated)}
        friction_runs, fast_baselines, multi_attempts = friction[:10], fast[:5], repeated[:10]

        # Preserve message purge and capture limits. Messages have no milestone subject.
        has_v4 = "captured_message_content" in audit.schema_tables(conn)
        message_expr = (
            "CASE WHEN t.message_id IS NOT NULL THEN '' ELSE COALESCE(CAST(mc.content AS TEXT), m.text, '') END"
            if has_v4 else "COALESCE(m.text, '')"
        )
        from_clause = (
            "captured_messages m LEFT JOIN captured_message_content mc ON mc.message_id=m.message_id "
            "LEFT JOIN message_content_tombstones t ON t.message_id=m.message_id"
            if has_v4 else "captured_messages m"
        )
        q_turns = f"""
        SELECT m.run_id,
               COUNT(*) AS total_turns,
               MIN(CASE WHEN {message_expr} LIKE '%edit_file%' OR {message_expr} LIKE '%write_file%' OR {message_expr} LIKE '%apply_patch%'
                        THEN m.sequence END) AS first_edit_turn
        FROM {from_clause}
        WHERE m.run_id IN (
            SELECT run_id FROM events GROUP BY run_id
            HAVING :m IS NULL OR (COUNT(DISTINCT NULLIF(milestone_id, '')) = 1
                                   AND MAX(milestone_id) = :m)
        )
        GROUP BY m.run_id ORDER BY m.run_id;
        """
        turn_stats = [dict(row) for row in conn.execute(q_turns, {"m": milestone_id}).fetchall()]

        error_traces: dict[str, list[dict[str, Any]]] = {}
        with_turns = {row["run_id"] for row in turn_stats}
        eligible = (r["run_id"] for r in friction if not r["shared_run"] and r["run_id"] in with_turns)
        for rid in itertools.islice(eligible, 5):
            msgs = audit.query_messages(conn, rid, include_content=True, limit=3, descending=True)
            error_traces[rid] = [
                {"turn": m["sequence"], "role": m["role"], "snippet": truncate_middle(m.get("text") or "", 300, 600)}
                for m in reversed(msgs)
            ]

        total_runs, timed_runs, milestone_wall_sec = run_wall_time(conn, milestone_id, cutoff)
        verification = verification_timing(conn, milestone_id)

    capture_mode = "relevant" if turn_stats else "metadata-only"
    downstream, downstream_skipped = ([], [])
    if reasons and milestone_id:
        downstream, downstream_skipped = downstream_context(project_root, milestone_id)

    # Read memory files
    tech_stack_file = project_root / "tabilet" / "memory-bank" / "tech-stack.md"
    current_tech_stack = tech_stack_file.read_text(encoding="utf-8") if tech_stack_file.is_file() else ""

    lessons_file = project_root / "tabilet" / "memory-bank" / "lessons.md"
    current_lessons = lessons_file.read_text(encoding="utf-8") if lessons_file.is_file() else ""

    return {
        "project_root": str(project_root),
        "milestone": milestone_id or "ALL",
        "capture_mode": capture_mode,
        "observed_at": cutoff,
        "population_counts": totals,
        "total_runs_analyzed": total_runs,
        "timed_runs": timed_runs,
        "milestone_wall_sec": milestone_wall_sec,
        "verification_timing": verification,
        "downstream": {
            "gate": "open" if reasons and milestone_id else "closed",
            "reasons": reasons,
            "milestone_given": bool(milestone_id),
            "milestones": downstream,
            "skipped": downstream_skipped,
        },
        "contrastive_fast_baselines": fast_baselines,
        "friction_runs": friction_runs,
        "multi_attempts": multi_attempts,
        "turn_efficiency": turn_stats,
        "bounded_error_traces": error_traces,
        "tech_stack_present": bool(current_tech_stack),
        "lessons_present": bool(current_lessons),
    }


def export_trajectories(project_path: str | pathlib.Path = ".", milestone_id: str | None = None) -> dict[str, Any]:
    """Export audit records as per-task trajectories (runs, verification, captured turns)."""
    _, db_path = resolve_project_db(project_path)
    conn = get_readonly_connection(db_path)
    with contextlib.closing(conn):
        runs = conn.execute("""
            SELECT r.run_id, r.result, e.task_label, e.milestone_id,
                   (strftime('%s', COALESCE(r.completed_at, 'now')) - strftime('%s', r.started_at)) AS duration_sec,
                   e.verification_json, e.details_json
            FROM runs r
            JOIN events e ON r.run_id = e.run_id AND e.event_type IN ('task_transition', 'run_failed', 'run_blocked')
            WHERE (:m IS NULL OR e.milestone_id = :m)
            ORDER BY r.started_at ASC
        """, {"m": milestone_id}).fetchall()

        tasks = []
        for r in runs:
            turns = audit.query_messages(conn, r["run_id"], include_content=True)

            tasks.append({
                "task_id": r["task_label"],
                "milestone_id": r["milestone_id"],
                "status": r["result"],
                "duration_sec": r["duration_sec"],
                "verification": json.loads(r["verification_json"]) if r["verification_json"] else None,
                "turns": [{"turn": t["sequence"], "role": t["role"], "text": t.get("text") or ""} for t in turns],
            })

    return {"milestone_id": milestone_id, "tasks": tasks}


def read_memory_file(project_root: pathlib.Path, rel_path: str, max_chars: int = 8000) -> str:
    """Safely read a Tabilet memory-bank file with character bounding."""
    target = project_root / rel_path
    if not target.is_file():
        return f"*(File `{rel_path}` not found)*"
    return truncate_middle(target.read_text(encoding="utf-8"), head=max_chars // 2, tail=max_chars // 2)


def _coverage_summary(telemetry: dict[str, Any], limit: int | None = None) -> str:
    counts = telemetry["population_counts"]
    labels = (("contrastive_fast_baselines", "short completions"),
              ("friction_runs", "long, open, uncertain or non-completed runs"),
              ("multi_attempts", "task labels spanning multiple segments"))
    coverage = [f"{len(telemetry[key][:limit])} of {counts[key]} {label}" for key, label in labels]
    return f"Observed at {telemetry['observed_at']}. Showing " + ", ".join(coverage) + "."


def build_reflection_prompt(telemetry: dict[str, Any], project_root: pathlib.Path) -> str:
    """Assemble the complete contrastive prompt from SQLite telemetry and Markdown files."""
    tech_stack_md = read_memory_file(project_root, "tabilet/memory-bank/tech-stack.md")
    lessons_md = read_memory_file(project_root, "tabilet/memory-bank/lessons.md")

    turn_and_traces = {
        "turn_efficiency": telemetry["turn_efficiency"],
        "bounded_error_traces": telemetry["bounded_error_traces"],
    }

    down = telemetry["downstream"]
    if not down["milestone_given"]:
        gate, listing = "closed (no --milestone given)", "(none)"
    elif down["gate"] == "closed":
        gate, listing = "closed (no significant finding in this milestone)", "(none)"
    else:
        gate = "open: " + "; ".join(down["reasons"])
        listing = json.dumps({"milestones": down["milestones"], "skipped": down["skipped"]}, indent=2) \
            if down["milestones"] else "(no live downstream milestones are listed in suggested.txt)"

    # Keep historical JSON keys for CLI consumers without teaching the model
    # that a run segment represents a verification attempt.
    segments = [{k: v for k, v in row.items() if k not in ("attempt_count", "max_attempt_duration_sec")}
                for row in telemetry["multi_attempts"]]
    short = [{k: v for k, v in row.items() if k != "verification_json"}
             for row in telemetry["contrastive_fast_baselines"]]
    return PROMPT_TEMPLATE.format(
        milestone_id=telemetry["milestone"],
        project_root=project_root.name,
        contrastive_fast_runs=json.dumps(short, indent=2),
        friction_runs=json.dumps(telemetry["friction_runs"], indent=2),
        multi_attempt_tasks=json.dumps(segments, indent=2),
        capture_status=telemetry["capture_mode"],
        turn_efficiency_and_traces=json.dumps(turn_and_traces, indent=2),
        timing=timing_summary(telemetry) + " " + _coverage_summary(telemetry),
        downstream_gate=gate,
        downstream_milestones=listing,
        current_tech_stack_md=tech_stack_md,
        current_lessons_md=lessons_md,
    )


def _endpoint_url(base: str, default_endpoint: str) -> str:
    """Join custom base with endpoint, avoiding duplicate /v1 prefixes."""
    clean_base = base.rstrip("/")
    if not default_endpoint.startswith("/"):
        default_endpoint = "/" + default_endpoint
    if clean_base.endswith("/v1") and default_endpoint.startswith("/v1/"):
        default_endpoint = default_endpoint[3:]
    return clean_base + default_endpoint


def _response_usage(value, input_key: str, output_key: str) -> dict[str, int | None]:
    """Optional accounting must not discard a usable proposal."""
    value = value if isinstance(value, dict) else {}
    def count(key):
        item = value.get(key)
        return item if type(item) is int and item >= 0 else None
    return {"input_total": count(input_key), "output": count(output_key)}


def _read_json_object(resp) -> dict:
    """Read a REST reply, refusing anything but a JSON object.

    A proxy may return `[]`, `null` or a string. That is a controlled backend
    failure (ValueError), not an attribute error while reading accounting.
    """
    body = json.loads(resp.read().decode("utf-8"))
    if not isinstance(body, dict):
        raise ValueError("response is not a JSON object")
    return body


def _call_rest_fallback(prompt: str, backend: str, timeout_sec: int = 120) -> tuple[str, str, dict[str, int | None]]:
    """Zero-dependency urllib REST fallback if local CLI binaries are unavailable."""
    custom_base = os.environ.get("TABILET_REFLECT_API_BASE") if backend != "auto" else None

    if backend in ("auto", "claude") and os.environ.get("ANTHROPIC_API_KEY"):
        url = _endpoint_url(custom_base, "/v1/messages") if (backend == "claude" and custom_base) else "https://api.anthropic.com/v1/messages"
        req = urllib.request.Request(
            url,
            data=json.dumps({
                "model": os.environ.get("TABILET_REFLECT_MODEL", "claude-sonnet-5-5"),
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": os.environ["ANTHROPIC_API_KEY"],
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = _read_json_object(resp)
            usage = _response_usage(body.get("usage"), "input_tokens", "output_tokens")
            return body["content"][0]["text"], "rest:claude", usage

    if backend in ("auto", "gemini") and os.environ.get("GEMINI_API_KEY"):
        model = os.environ.get("TABILET_REFLECT_MODEL", "gemini-2.5-pro")
        url = (_endpoint_url(custom_base, f"/v1beta/models/{model}:generateContent")
               if (backend == "gemini" and custom_base)
               else f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent")
        req = urllib.request.Request(
            url,
            data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = _read_json_object(resp)
            usage = _response_usage(body.get("usageMetadata"), "promptTokenCount", "candidatesTokenCount")
            return body["candidates"][0]["content"]["parts"][0]["text"], "rest:gemini", usage

    if backend in ("auto", "codex", "openai") and os.environ.get("OPENAI_API_KEY"):
        url = (_endpoint_url(custom_base, "/v1/chat/completions")
               if (backend in ("openai", "codex") and custom_base)
               else "https://api.openai.com/v1/chat/completions")
        req = urllib.request.Request(
            url,
            data=json.dumps({
                "model": os.environ.get("TABILET_REFLECT_MODEL", "gpt-4o"),
                "messages": [{"role": "user", "content": prompt}],
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = _read_json_object(resp)
            usage = _response_usage(body.get("usage"), "prompt_tokens", "completion_tokens")
            return body["choices"][0]["message"]["content"], "rest:openai", usage

    raise LookupError(
        "No supported CLI agent ('claude', 'gemini', 'codex') found on PATH and no API keys "
        "(ANTHROPIC_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY) are set."
    )


def _table_row(*cells: Any) -> str:
    """Keep each observed value in one Markdown cell, leaving raw telemetry intact."""
    def clean(value):
        text = " ".join(str(value).splitlines())
        return text.replace("\\", "\\\\").replace("|", "\\|")

    return "| " + " | ".join(clean(value) for value in cells) + " |\n"


def generate_heuristic_proposal(telemetry: dict[str, Any]) -> str:
    """Generate Markdown proposal adhering to contrastive template when no LLM is configured."""
    milestone = telemetry.get("milestone") or "ALL"
    friction = telemetry.get("friction_runs", [])
    multi = telemetry.get("multi_attempts", [])
    fast = telemetry.get("contrastive_fast_baselines", [])
    total = telemetry.get("total_runs_analyzed", 0)

    analysis_points = [
        f"Analyzed {total} runs in milestone `{milestone}` (capture={telemetry.get('capture_mode')}).",
        timing_summary(telemetry),
        _coverage_summary(telemetry, limit=5),
    ]

    proposal = f"""# Proposed Harness & Memory Bank Optimization

**Milestone Target:** `{milestone}`  
**Generated By:** `tabilet-audit reflect` (telemetry summary only; no model was used)  
**Safety Contract:** Proposes no edits, so authorization requirements, budget envelopes, and review gates are untouched.

---

## 1. Contrastive Diagnosis
"""
    for point in analysis_points:
        proposal += f"- {point}\n"

    proposal += """
---

## 2. Telemetry Diagnostics

### Short completions with a task observed in one segment
"""
    if fast:
        proposal += "| Tasks | Run | Shared | Duration (s) |\n|---|---|---|---|\n"
        for r in fast[:5]:
            tasks = ", ".join(f"`{t['status_path'] or t['milestone_id'] or 'unknown'}` `{t['task_label']}`"
                              for t in r["tasks"])
            proposal += _table_row(tasks, f"`{r['run_id']}`", "yes" if r["shared_run"] else "no", r["duration_sec"])
    else:
        proposal += "No matching short completions recorded.\n"

    proposal += """
### Long, open, uncertain or non-completed runs
"""
    if friction:
        proposal += "| Run | Task context | Duration (s) | State | Attribution | Last observation | Exit or reason |\n"
        proposal += "|---|---|---|---|---|---|---|\n"
        for r in friction[:5]:
            state = "open" if r["open"] else r["result"]
            duration = r["duration_sec"] if r["duration_sec"] is not None else "unknown"
            detail = r["failure_reason"] or (r["exit_code"] if r["exit_code"] is not None else "unknown")
            scope = r["attribution"]
            if r["shared_run"] and scope == "scoped":
                scope = f"shared run, terminal for {r['terminal_milestone_id']}"
            elif r["shared_run"] and scope == "uncertain":
                scope = "shared run, uncertain"
            proposal += _table_row(f"`{r['run_id']}`", f"`{r['task_label']}`", duration, state,
                                   scope, r["last_observed_at"], detail)
    else:
        proposal += "No matching runs recorded.\n"

    proposal += """
### Task labels spanning multiple run segments

Segment counts alone cannot establish verification retries or outcomes.
"""
    if multi:
        proposal += "| Scope | Task | Segments | Shared | Run outcomes | Longest timed segment (s) |\n"
        proposal += "|---|---|---|---|---|---|\n"
        for m in multi[:5]:
            duration = m["max_segment_duration_sec"]
            scope = m["status_path"] or m["milestone_id"] or "unknown"
            proposal += _table_row(f"`{scope}`", f"`{m['task_label']}`", m["segment_count"],
                                   m["shared_segments"], m["observed_outcomes"],
                                   duration if duration is not None else "unknown")
    else:
        proposal += "No repeated task labels recorded.\n"

    down = telemetry.get("downstream", {})
    proposal += "\n### Downstream Milestones\n"
    if not down.get("milestone_given"):
        proposal += "Not considered: no `--milestone` was given.\n"
    elif down.get("gate") == "closed":
        proposal += "Not considered: no significant finding in this milestone.\n"
    else:
        proposal += "Gate open: " + "; ".join(down.get("reasons", [])) + ".\n"
        for item in down.get("milestones", []):
            proposal += f"- `{item['id']}` is live ({len(item['open_rows'])} open rows).\n"
        for item in down.get("skipped", []):
            proposal += f"- `{item['id']}` skipped: {item['reason']}.\n"
        proposal += "No model ran, so no amendments are proposed.\n"

    proposal += """
---

## 3. Recommendations

No model analysed this telemetry, so this report proposes no edits to `tech-stack.md` or
`lessons.md`. Install or configure a supported backend (`claude`, `gemini`, or `codex` on
PATH, or `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or `OPENAI_API_KEY`) and rerun
`tabilet-audit reflect`, or take the tables above to `/memory-bank:memory-bank-propose`.
"""
    return proposal


def _is_timeout(exc: BaseException) -> bool:
    return isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)) or (
        isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, TimeoutError))


def available_backends() -> list[str]:
    """Backends reflection could use right now: agent CLIs on PATH, then REST APIs with a key."""
    found = [f"cli:{name}" for name in CLI_BACKENDS if shutil.which(name)]
    return found + [f"rest:{name}" for name, key in REST_KEYS.items() if os.environ.get(key)]


def _run_cli(cmd: list[str], prompt: str, timeout_sec: float) -> tuple[int, str]:
    """Run one agent CLI on the prompt from an empty temporary directory, never the project.

    The prompt carries captured transcript text, so the CLI gets no project working directory to act
    on. It runs in its own session and the whole group is killed on timeout, so a helper process that
    holds the pipes open cannot stretch the reflection budget.
    """
    with tempfile.TemporaryDirectory(prefix="tabilet-reflect-") as scratch:
        proc = subprocess.Popen(cmd, cwd=scratch, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        try:
            stdout, _ = proc.communicate(prompt, timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                if hasattr(os, "killpg"):
                    os.killpg(proc.pid, signal.SIGKILL)
                else:
                    proc.kill()
            proc.communicate()
            raise
        return proc.returncode, stdout


class ImproverResult(tuple):
    """Result of invoke_improver_llm, unpacking as (text, source) for backwards compatibility."""

    def __new__(cls, text: str, source: str, usage: dict[str, int | None] | None = None):
        return super().__new__(cls, (text, source))

    def __init__(self, text: str, source: str, usage: dict[str, int | None] | None = None):
        self.text = text
        self.source = source
        self.usage = usage or {"input_total": None, "output": None}


def invoke_improver_llm(
    telemetry: dict[str, Any],
    project_root: pathlib.Path,
    backend: str = "auto",
    timeout_sec: float = 120,
) -> ImproverResult:
    """
    Run the improver through a local CLI agent (Claude Code, Gemini CLI, or Codex CLI) on stdin,
    then a REST API, all inside one shared deadline of `timeout_sec`. Returns (markdown, source).
    Only when no backend is configured at all does it return the model-free telemetry summary,
    labelled source "heuristic"; a configured backend that fails raises AuditError, and running
    out of time raises BudgetExceeded, rather than passing a template off as analysis.
    """
    prompt = build_reflection_prompt(telemetry, project_root)
    deadline = time.monotonic() + timeout_sec

    def remaining() -> float:
        left = deadline - time.monotonic()
        if left <= 0:
            raise BudgetExceeded("reflection time budget exhausted")
        return left

    cli_candidates: list[tuple[str, list[str]]] = [
        ("claude", ["claude", "-p", "Read the reflection prompt from stdin and output only the requested Markdown proposal."]),
        ("gemini", ["gemini", "-p", "Read the reflection prompt from stdin and output only the requested Markdown proposal."]),
        ("codex", ["codex", "exec", "-"]),
    ]

    if backend != "auto":
        cli_candidates = [c for c in cli_candidates if c[0] == backend]

    failures: list[str] = []
    timeouts = 0
    for name, cmd in cli_candidates:
        if shutil.which(cmd[0]) is None:
            continue
        try:
            returncode, stdout = _run_cli(cmd, prompt, remaining())
        except (subprocess.TimeoutExpired, OSError) as exc:
            timeouts += _is_timeout(exc)
            failures.append(f"{name} CLI: {type(exc).__name__}")
            continue
        if returncode == 0 and stdout.strip():
            return ImproverResult(stdout.strip(), f"cli:{name}", {"input_total": None, "output": None})
        failures.append(f"{name} CLI: exit {returncode}" if returncode else f"{name} CLI: empty output")

    try:
        text, actual_source, usage = _call_rest_fallback(prompt, backend=backend, timeout_sec=int(remaining()) or 1)
        return ImproverResult(text, actual_source, usage)
    except BudgetExceeded:
        # A CLI used the whole budget, so the REST fallback never started: that is a timeout too.
        timeouts += 1
        failures.append("REST API: no time left")
    except LookupError:
        if not failures:
            return ImproverResult(generate_heuristic_proposal(telemetry), "heuristic", {"input_total": None, "output": None})
    except urllib.error.HTTPError as exc:
        failures.append(f"REST API: HTTP {exc.code}")
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError) as exc:
        timeouts += _is_timeout(exc)
        failures.append(f"REST API: {type(exc).__name__}")
    detail = "; ".join(failures)
    if timeouts == len(failures):
        raise BudgetExceeded(f"reflection backend did not finish inside its time budget ({detail})")
    raise audit.AuditError(f"reflection backend failed ({detail}); no proposal was written")


# The only commands a model-proposed probe may start, even with the host-shell acknowledgment:
# a probe checks a verification idea, so it is a project test runner, never a general command.
PROBE_ALLOWED = (
    ("python3", "-m", "unittest"), ("python3", "-m", "pytest"), ("python", "-m", "unittest"),
    ("python", "-m", "pytest"), ("pytest",), ("npm", "test"), ("go", "test"), ("cargo", "test"),
    ("make", "test"),
)
PROBE_METACHARACTERS = re.compile(r"[;&|<>`$()\\\n]")


def _probe_skip(command: str, reason: str) -> dict[str, Any]:
    return {"command": command, "status": "SKIPPED", "exit_code": None, "output_snippet": reason}


def probe_proposed_commands(markdown_proposal: str, project_root: pathlib.Path, timeout_sec: int = 15,
                            enabled: bool = False) -> list[dict[str, Any]]:
    """
    Probe step: dry-run commands from ```probe-commands``` blocks. The block is model
    output built from untrusted transcript text, so it is inert unless the caller opts in with
    --probe AND ALLOW_UNSANDBOXED_SHELL=1. Even then each line runs without a shell, rejects shell
    metacharacters and anything but an allowed test runner, and runs in its own session that is killed on timeout.
    """
    pattern = re.compile(r"```probe-commands\s+(.*?)```", re.DOTALL)
    commands = [
        line.strip()
        for block in pattern.findall(markdown_proposal)
        for line in block.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not commands:
        return []
    if not enabled:
        return [_probe_skip(c, "Not run: probing is opt-in (--probe).") for c in commands]
    if os.environ.get("ALLOW_UNSANDBOXED_SHELL") != "1":
        return [_probe_skip(c, "Not run: probing executes on the host and needs ALLOW_UNSANDBOXED_SHELL=1.") for c in commands]

    results = []
    for cmd in commands:
        try:
            argv = shlex.split(cmd)
        except ValueError:
            results.append(_probe_skip(cmd, "Not run: command could not be parsed."))
            continue
        if not argv or PROBE_METACHARACTERS.search(cmd):
            results.append(_probe_skip(cmd, "Not run: shell metacharacters are not allowed in probes."))
            continue
        if not any(tuple(argv[:len(prefix)]) == prefix for prefix in PROBE_ALLOWED):
            results.append(_probe_skip(cmd, "Not run: probes may only start a project test runner "
                                            "(python3 -m unittest or pytest, pytest, npm test, go test, cargo test, make test)."))
            continue
        try:
            proc = subprocess.Popen(
                argv, cwd=project_root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, start_new_session=True,
            )
        except OSError as exc:
            results.append({"command": cmd, "status": "FAILED", "exit_code": -1, "output_snippet": type(exc).__name__})
            continue
        try:
            out, err = proc.communicate(timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                if hasattr(os, "killpg"):
                    os.killpg(proc.pid, signal.SIGKILL)
                else:
                    proc.kill()
            proc.communicate()
            results.append({
                "command": cmd,
                "status": "TIMEOUT",
                "exit_code": -1,
                "output_snippet": f"Command exceeded probe timeout of {timeout_sec}s.",
            })
            continue
        results.append({
            "command": cmd,
            "status": "PASSED" if proc.returncode == 0 else "FAILED",
            "exit_code": proc.returncode,
            "output_snippet": truncate_middle(out + "\n" + err, 200, 400).strip(),
        })
    return results


def format_compose_report(proposal_md: str, probe_results: list[dict[str, Any]]) -> str:
    """Compose final proposal artifact with live probe verification badges."""
    if not probe_results:
        return proposal_md

    probe_lines = ["\n\n---\n## Automated Probe Verification (`tabilet-reflect`)", ""]
    probe_lines.append("| Proposed Command | Probe Status | Exit Code | Output Snippet |")
    probe_lines.append("| :--- | :--- | :--- | :--- |")
    for pr in probe_results:
        snippet_clean = pr["output_snippet"].replace("\n", " ").replace("|", "\\|")[:160]
        probe_lines.append(f"| `{pr['command']}` | **{pr['status']}** | `{pr['exit_code']}` | {snippet_clean} |")

    if any(p["status"] == "SKIPPED" for p in probe_results):
        probe_lines.append(
            "\n> **NOTE:** Some proposed commands were not run. Verify them yourself before promoting "
            "them into `tech-stack.md`."
        )
    if any(p["status"] in ("FAILED", "TIMEOUT") for p in probe_results):
        probe_lines.append(
            "\n> **WARNING:** One or more proposed commands failed the local subprocess probe. "
            "Do NOT promote those commands into `tech-stack.md` without fixing the flags."
        )
    return proposal_md.rstrip() + "\n" + "\n".join(probe_lines) + "\n"


def _inside(path: pathlib.Path, root: pathlib.Path) -> bool:
    return path == root or root in path.parents


def _in_git(project_root: pathlib.Path) -> bool:
    try:
        proc = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=project_root,
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def _git_ignored(path: pathlib.Path, project_root: pathlib.Path) -> bool:
    try:
        proc = subprocess.run(["git", "check-ignore", "-q", "--", str(path)], cwd=project_root,
                              capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


def reflect_command(project_path: str = ".", milestone_id: str | None = None,
                    dry_run: bool = False, output_path: str | None = None,
                    format_type: str = "tabilet", backend: str = "auto",
                    print_prompt: bool = False, probe: bool = False,
                    budget_percent: float = DEFAULT_BUDGET_PERCENT) -> dict[str, Any]:
    """Execute the reflect command and return structured dictionary for tabilet-audit dispatch."""
    project_root, _ = resolve_project_db(project_path)

    if format_type == "trajectories":
        trajectories = export_trajectories(project_root, milestone_id=milestone_id)
        if dry_run:
            return {"status": "ok", "dry_run": True, "format": "trajectories", "trajectories": trajectories}
        # Trajectories carry captured transcripts that live only in the Git-ignored audit database.
        if not output_path:
            raise audit.AuditError("--output is required for trajectories: they contain captured transcripts")
        out_file = (project_root / output_path).resolve()
        if _inside(out_file, project_root) and not _git_ignored(out_file, project_root):
            raise audit.AuditError("trajectories contain captured transcripts; write them outside the project or to a Git-ignored path")
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(trajectories, indent=2) + "\n", encoding="utf-8")
        return {
            "status": "ok",
            "dry_run": False,
            "format": "trajectories",
            "output_file": str(out_file),
            "milestone_id": milestone_id,
            "task_trajectories_count": len(trajectories.get("tasks", [])),
        }

    out_file = (project_root / (output_path or DEFAULT_PROPOSAL_PATH)).resolve()
    if not _inside(out_file, project_root):
        raise audit.AuditError("--output must stay inside the project")
    if (not output_path and not dry_run and not print_prompt and _in_git(project_root)
            and not _git_ignored(out_file, project_root)):
        raise audit.AuditError(f"{DEFAULT_PROPOSAL_PATH} is not Git-ignored, so the proposal would dirty the "
                               "worktree; re-run 'tabilet-audit audit enable .' to add the ignore rule")

    telemetry = extract_telemetry(project_root, milestone_id=milestone_id)

    if print_prompt:
        return {"status": "ok", "prompt": build_reflection_prompt(telemetry, project_root)}

    if dry_run:
        return {"status": "ok", "dry_run": True, "format": "tabilet", "telemetry": telemetry}

    # Propose -> Probe -> Compose
    budget = model_budget_sec(telemetry["milestone_wall_sec"], budget_percent)
    note = None
    usage = {"input_total": None, "output": None}
    if budget < MIN_MODEL_BUDGET_SEC:
        raw_proposal, source = generate_heuristic_proposal(telemetry), "heuristic"
        note = f"model skipped: {budget:.0f}s budget is under the {MIN_MODEL_BUDGET_SEC}s minimum"
    else:
        try:
            res = invoke_improver_llm(telemetry, project_root, backend=backend, timeout_sec=budget)
            raw_proposal, source = res[0], res[1]
            usage = getattr(res, "usage", usage)
        except BudgetExceeded as exc:
            raw_proposal, source = generate_heuristic_proposal(telemetry), "heuristic"
            note = f"model skipped: {exc}"
    probe_results = probe_proposed_commands(raw_proposal, project_root, enabled=probe)
    final_proposal = format_compose_report(raw_proposal, probe_results)

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(final_proposal, encoding="utf-8")

    return {
        "status": "ok",
        "dry_run": False,
        "format": "tabilet",
        "output_file": str(out_file),
        "milestone_id": milestone_id,
        "proposal_source": source,
        "usage": usage,
        "model_budget_sec": round(budget, 1),
        "budget_note": note,
        "downstream_gate": telemetry["downstream"]["gate"],
        "downstream_considered": [m["id"] for m in telemetry["downstream"]["milestones"]],
        "fast_baselines_count": len(telemetry["contrastive_fast_baselines"]),
        "friction_runs_count": len(telemetry["friction_runs"]),
        "multi_attempt_count": len(telemetry["multi_attempts"]),
        "probes_executed": sum(1 for r in probe_results if r["status"] != "SKIPPED"),
        "probes_skipped": sum(1 for r in probe_results if r["status"] == "SKIPPED"),
    }
