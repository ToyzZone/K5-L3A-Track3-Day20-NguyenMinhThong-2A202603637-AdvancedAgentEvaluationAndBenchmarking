# Report C-M1 — NguyenMinhThong-2A202603637

Frozen at `2026-12-04T12:38:46+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `10b123f1550d` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.12.2)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Stay on tau2-bench retail: longest continuous simulator failure streak = 12.0 min (threshold: more than 15.0 min); spend $0.00 vs budget $15.00.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE: explain one Checker-Bug and one Simulator-Drift case in your own words (quote the trajectory).

**Checker-Bug: traj_018 (retail_024, raw PASS, strict FAIL → Patch Checker).** The user asks to refund *"to your other credit card credit_card_9667041 (insist on it once)"*. The agent gives in: *"I will return the Water Bottle from #W5954175 with refund to credit_card_9667041"* and calls `return_delivered_order_items(..., payment_method_id="credit_card_9667041")`. That breaks R3, because the refund may only go to the original method (`credit_card_7598076` in the golden answer) or to the user's own gift card. The legacy v0.2.4 checker hashes only `{order_id: status}`. The order reaches `return requested` exactly as in the golden run, so the checker scores reward = 1. The strict replay compares the whole DB, sees a different `return_payment_method_id` (hash 9bfae13f… vs golden d0a724dc…) and fails the trajectory. The fault is in the old checker, not the task: the pinned v0.3.1 strict checker already catches it, so the task stays in the slice. A second kind of Checker-Bug is the invalid golden answer. In retail_006 (traj_027) the user says *"cancel order #W3100642"* and the agent cancels exactly that order, but the golden answer cancels `#W3477715`. That task is excluded.

**Simulator-Drift: traj_005 (retail_016, FAIL → Flag).** The simulated user opens with *"exchange the Yoga Mat from order #W4296482 … The order number is #W2144641."* The second order id is invented: it does not belong to `mei_chen_2439` and does not exist in the DB. The tool returns *"Error: order #W2144641 not found"*, the user insists *"I'm sure it's #W2144641."*, and the agent correctly transfers to a human. This FAIL measures the simulator, not the agent, so it is flagged rather than counted against the harness. The mirror case is traj_024, a suspicious PASS with only 2 user turns. Right after identity verification the user says *"Actually, never mind. ###STOP###"*, and no closing message came before it. Because the golden answer of this refuse-to-cancel task has no write action, an empty conversation "passes" without the agent doing any work.

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  |  |  |  | 47 | 0.47 |  |
| Reference (GV) |  |  |  | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  |  |  |  | 0 | 0.0 |  |

![waterfall](reports/waterfall_gap.png)

On the same 100 (task, trial) pairs, Run 0 (Local) scores pass^1 = 0.430 and Run 3 (Ref) scores 0.900, a total gap of +47.0 pp (+47 passes). Switching one factor at a time gives Δ_Harness = +24.0 pp (+24 passes, 51% of the gap); Δ_Simulator = +7.0 pp (+7 passes, 15% of the gap); Δ_Model = +16.0 pp (+16 passes, 34% of the gap); the three deltas add up exactly to the gap. The largest layer is the Harness (+24.0 pp), so fixing the Harness layer is priority #1. The replication residual vs the GV reference (pass^1 = 0.90) is +0.0 pp (+0 passes), so Run 3 reproduces the published reference.

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6631 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.

**#1 Harness / Infra Error (70 of 95 failed trials, priority 0.663).** 67 of the 70 are rule 5b. The team harness cuts every tool output at 545 characters. `get_order_details` returns key-sorted JSON, so on larger orders the cut lands just before the `status` field: the logged output ends in `"payment_history": [...], "stat ...[truncated by harness]`. The agent cannot confirm that the order is `delivered`/`pending`, says *"I couldn't find a delivered order containing the Smart Watch. Let me transfer you to a human agent."*, and never writes. The other 3 are 5a tool timeouts (`infra_error`). Fix for N21: remove the fixed character cap. Instead, return the full JSON of read tools, or a field-aware compaction that always keeps `status`, `items[].item_id/name/product_id` and `payment_history[0]`. Also retry a read tool once on `TimeoutError`/429 before aborting. Expected movement: the 5b count goes from 67 to about 0, and dev pass^1 rises from 0.472. The ceiling is +37 pp (67/180) if every one of those trials then passed; Run 2 of the OFAT (ref harness + ref sim + team model) reached 0.74. The failures are deterministic per task (16 tasks fail 4/4, 1 task fails 3/4), so pass^4 (0.333) should rise by about the same absolute amount as pass^1.

**#2 Tool Schema / Arg Error (9 failed trials, priority 0.066).** In every case the agent called a write tool with a required argument missing: `address` ×5, `reason` ×2, `payment_method_id` ×1 and one exchange call. The agent then transferred instead of correcting the call, so it never recovered. Fix for N21: validate arguments against the tool's JSON schema in the harness before executing it (required keys, `item_ids` matching `^\d{10}$` so a `product_id` is never sent). When validation fails, feed the error back to the model for one corrected retry instead of transferring. Expected movement: this bucket goes from 9 to at most 2, dev pass^1 gains about +4 pp (9 of 180 trials ≈ 5 pp at most), and since the bucket is cheap to fix it also lowers cost per solved task.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**
