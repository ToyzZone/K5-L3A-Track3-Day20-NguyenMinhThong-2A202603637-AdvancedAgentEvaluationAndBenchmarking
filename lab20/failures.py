"""Block 3.3 — 5-bucket MECE failure breakdown of the dev-baseline run.

Every FAILED trial (final attempt status 'fail' or 'error') gets exactly ONE bucket: the first rule that fires.

  5a Harness / Infra Error        status == 'error' OR termination_reason in {'infra_error', 'max_turns'}
  4 Simulator / Ambiguity Breakdown   audit.sim_drift_evidence(...) fires OR audit.has_uncertainty(...)
  2 Tool Schema / Arg Error       a WRITE tool call returned "Error: ..." and no LATER call to the same tool name
                                  succeeded (the agent never recovered)
  1 Policy / Reasoning Violation  replaying the successful write calls in order on a fresh env, at least one
                                  violates policy_rules.check_action (evaluated on the DB *before* that call)
  5b Harness / Infra Error        some TOOL message contains "[truncated by harness]" AND the trajectory has no
                                  successful write call (the agent never saw the data it needed)
  3 Context / State Tracking Loss  the agent performed FEWER successful write calls than the golden answer has,
                                  or wrote to an order that no golden action touches
  Other                           none of the above (should stay < 15 %)

Evaluation order: 5a -> 4 -> 2 -> 1 -> 5b -> 3 -> Other (MECE by construction).
"""
from __future__ import annotations

import copy
import json
from collections import Counter

from benchmarks.tau2_bench_lite import RetailEnv, WRITE_TOOLS, load_fresh_db

from . import audit
from .common import FAILURE_BUCKETS, OTHER_BUCKET, tool_calls_with_results, user_messages
from .ofat import final_attempts
from .policy_rules import check_action

TRUNC = "[truncated by harness]"


def classify_failure(rec: dict, task: dict, rules: dict, fresh_db: dict | None = None) -> tuple[str, str]:
    """Return (bucket, evidence) for ONE failed final attempt."""
    fresh_db = fresh_db or load_fresh_db()
    calls = tool_calls_with_results(rec)
    good_writes = audit.successful_write_calls(rec)
    infra, sim, tool, policy, state = (FAILURE_BUCKETS[4], FAILURE_BUCKETS[3], FAILURE_BUCKETS[1],
                                       FAILURE_BUCKETS[0], FAILURE_BUCKETS[2])
    # 5a — the run itself broke
    if rec["status"] == "error" or rec.get("termination_reason") in ("infra_error", "max_turns"):
        return infra, f"5a: status={rec['status']}, termination_reason={rec.get('termination_reason')}"
    # 4 — simulator drift or an unresolved user
    drift = audit.sim_drift_evidence(rec, task, fresh_db, rules)
    if drift:
        return sim, f"4: {drift}"
    if audit.has_uncertainty(rec, rules):
        quote = next(t for t in user_messages(rec) if any(m in t.lower() for m in rules["uncertainty_markers"]))
        return sim, f"4: user could not resolve the request: {quote[:60]!r}"
    # 2 — a write call errored and the same tool never succeeded afterwards
    for i, (tc, res) in enumerate(calls):
        if tc["name"] in WRITE_TOOLS and res.startswith("Error"):
            if not any(t2["name"] == tc["name"] and not r2.startswith("Error") for t2, r2 in calls[i + 1:]):
                return tool, f"2: {tc['name']} ({tc['id']}) returned {res[:80]!r}, never recovered"
    # 1 — replay the successful writes, checking the policy on the DB *before* each one
    env = RetailEnv(db=copy.deepcopy(fresh_db))
    for tc in good_writes:
        broken = check_action(env.db, tc["name"], tc["arguments"])
        if broken:
            return policy, (f"1: {tc['name']} on {tc['arguments'].get('order_id')} violates {', '.join(broken)} "
                            f"(args {json.dumps(tc['arguments'], sort_keys=True)[:90]})")
        env.call(tc["name"], tc["arguments"])
    # 5b — harness truncated a tool output and the agent never managed a write
    if not good_writes and any(TRUNC in m["content"] for m in rec["messages"] if m["role"] == "tool"):
        return infra, "5b: tool output '[truncated by harness]' and no successful write call"
    # 3 — the agent dropped an intent or wrote to the wrong order
    golden = task["golden_actions"]
    golden_orders = {a["arguments"].get("order_id") for a in golden}
    stray = [tc["arguments"].get("order_id") for tc in good_writes if tc["arguments"].get("order_id") not in golden_orders]
    if len(good_writes) < len(golden) or stray:
        return state, (f"3: {len(good_writes)} successful write(s) vs {len(golden)} golden"
                       + (f"; wrote to non-golden order(s) {stray}" if stray else ""))
    return OTHER_BUCKET, f"no rule fired ({len(good_writes)} write(s), termination={rec.get('termination_reason')})"


def failure_breakdown(records: list[dict], tasks: dict, rules: dict) -> list[dict]:
    """One row per failed trial, sorted by (task_id, trial): task_id, trial, attempt, status, bucket, evidence."""
    fresh = load_fresh_db()
    rows = []
    for (tid, trial), r in sorted(final_attempts(records).items()):
        if r["status"] == "pass":
            continue
        bucket, ev = classify_failure(r, tasks[tid], rules, fresh)
        rows.append({"task_id": tid, "trial": trial, "attempt": r["attempt"], "status": r["status"],
                     "bucket": bucket, "evidence": ev})
    return rows


def prioritise(rows: list[dict], leverage: dict[str, float]) -> list[dict]:
    """Frequency x Fix-Leverage matrix. One row per bucket in FAILURE_BUCKETS + [OTHER_BUCKET] with keys
    bucket, count, share (= count / total failures, round 4), leverage, priority_score (= share * leverage,
    round 4), rank (1 = highest score; ties broken by higher count, then bucket name). Sorted by rank."""
    total, counts = len(rows), Counter(r["bucket"] for r in rows)
    out = []
    for b in FAILURE_BUCKETS + [OTHER_BUCKET]:
        share = round(counts[b] / total, 4) if total else 0.0
        lev = leverage.get(b, 0.0)
        out.append({"bucket": b, "count": counts[b], "share": share, "leverage": lev,
                    "priority_score": round(share * lev, 4)})
    out.sort(key=lambda r: (-r["priority_score"], -r["count"], r["bucket"]))
    for rank, r in enumerate(out, 1):
        r["rank"] = rank
    return out
