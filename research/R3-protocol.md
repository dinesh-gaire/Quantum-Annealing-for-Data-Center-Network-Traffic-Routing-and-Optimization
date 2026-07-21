# R3 · Selecting a small set of route changes for data center traffic engineering

**R3-v1 · Design complete.** This is a prospective research protocol. The next stage is R4 reference implementation and correctness. No held-out results, hardware results or public preregistration are claimed.

[Roadmap](../RESEARCH_ROADMAP.md) · [Evidence and diagnostic](r3/evidence.md) · [Mathematics and proposed method](r3/formulation.md) · [Experiment specification](r3/evaluation.md) · [Design constants](r3/design.json)

## Main research question

> When a data center optimizer may consider 16 route changes, apply at most eight and spend one second per snapshot, does using bounds on omitted moves to extend an adaptive greedy selection reduce link-load imbalance more than a strong alternative selection rule, without material deterioration in peak utilization or overload?

**Working title** · *How Much Does a Restricted QUBO Miss? Budgeted Route Selection in Data Center Networks*

This is an offline, unsplittable routing study on a specified fabric. A demand is a controllable group with one incumbent and one offered alternative. The paper should explain **when the omitted choices matter and what a backend can still contribute after selection**. Quantum annealing is an explicit conditional backend experiment. With no verified direct access, use the QUBO title and restrict conclusions to classical solutions and encoding costs. Keep the formal university project title subject to supervisor requirements.

## Why this question

1. [R1](R1-literature-review.md) found precedents for elephant scheduling, critical-demand rerouting, limited neighborhoods, one-bit choices and pair search. A new search identified [Guo and Ke, §§3.6–3.9](https://arxiv.org/pdf/2609.32627), who already select coupled QUBO variables, bound within-subset gains and replay selections with different solvers for traffic-zone partitioning. The work is a preprint and a close methodological comparator.
2. [R2](R2-data-feasibility.md) found that the best pair helping only together beat the best individual move in **0/90** Facebook leaf–spine cases and **1/90** fat-tree cases. Such pairs are a weak sole motivation at a hashed start.
3. The [R3 design diagnostic](r3/evidence.md) found conflicts among the eight best individual changes in **90/90** Facebook leaf–spine development cases. Applying all eight yielded a median **23.42% shortfall relative to their summed predicted gain**. No improvement by the proposed method has been demonstrated. All 90 top-16 interaction graphs split into multiple components before enforcing the change budget. This makes fast classical solution of the restricted problem a serious competing explanation.
4. In the matched UNI1 check, grouping alone changed the number of windows with a joint-only opportunity from 20 to 33 of 36. Preserve this distinction. A rack aggregate is a modeling unit and can hide many connections.

## Proposed contribution and its limits

A small solver can produce the best answer within its shortlist while missing a much better route outside it. Develop and evaluate a **bound on the cost of excluding choices**. The main distinction from an inside-subset score is what can be inferred about unselected demands. No claim of being the first to use a mathematical ingredient is needed.

- Use a signed change in directed link loads for each group. Start with feasible adaptive greedy changes, recomputing their effects after each tentative move. For each outsider i, lower-bound the full pool cost conditional on changing i. Combine linear bounds with the residual load that up to seven other changes cannot cancel on individual links.
- Keep the greedy choices and fill remaining slots with the lowest forced-change bounds. This maximizes the worst omitted lower bound for fixed anchor choices and width. It can fail to maximize actual solution quality. Test it against greedy exchange, a favorable-coupling selector and direct algorithms.
- If U is a feasible restricted cost and L_out is the lowest bound for an omitted move, the cost lost by restricting selection is at most max(0, U − L_out). A zero bound proves a pool optimum is available within the selection. The guarantee is conditional on the offered alternatives. Report unresolved cases and check every theoretical conclusion on small instances.
- Solve disconnected objective components by change count, then combine their tables under one global cap. Measure the gap from omitted paths, omitted groups, backend error and any subsequent refinement separately. Penalty-induced connectivity is a property of the encoding.

See the [derivation, proof and algorithm](r3/formulation.md). The proposed scientific contribution is the **combination of this routing-specific exclusion test, an empirically tested selection rule and a measured boundary on solver value**. Its practical value and priority remain open. Full text access is still limited for three neighboring papers listed in the [evidence notes](r3/evidence.md).

## Primary decisions

| Dimension | Decision |
|---|---|
| Traffic information | Current realized snapshot as an offline oracle. No prediction, transport simulation or live installation. |
| Mathematical objective | Minimize C, the sum of squared directed fabric utilizations. Capacity is a soft normalization. Report actual overload distinctly. |
| Primary population | Independently generated 155-leaf, four-spine matrices. Equal weight to sparse and dense lognormal and hotspot strata. Known inputs and no dependency on third-party terms. |
| External relevance | Conditional Facebook rack-level test, UNI1 finer groups, optional UNI2, k=18 fat-tree and the logical UNI1 graph. Retain Nepal data as optional future validation. |
| Primary intervention | Greedy selection with exclusion bounds, followed by exact restricted component optimization with anytime fallback. |
| Primary comparator | One non-proposed selector chosen from the prespecified panel by development validation, then fixed across the entire test. Same path options, backend, clock and cap. |
| Primary metric | Difference in percentage points of initial utilization dispersion removed. Calculate 100(C₀−C)/(C₀−F), where F is the balanced fractional floor. Average over hashes within each matrix, then weight the four strata equally. |
| Practical threshold | Greater than 1.0 point with the paired interval entirely above that value. Require MLU and normalized excess guardrails for a favorable network interpretation. This is a design criterion. |
| Timing and repeats | 1,000 ms on one CPU thread, including scoring, encoding and validation. Three common path hashes. Three independent timed runs per randomized method per hash. No best-of-run reporting. |
| Evidence strength | 80–240 independently generated test matrices, count fixed by a precision pilot. Separate chronological trace analysis. No repeated solver sample is an independent traffic observation. |
| Quantum experiment | Replay identical restricted problems with and without direct hardware if available. Compare to exact component DP, constrained search, binary SA and tabu. Report penalties, embedding and complete timing. |

## Falsifiable hypotheses

**H1 · Primary superiority.** Let Δ be the candidate minus locked matched reference in mean relief points under the common deadline. Test the practical null Δ ≤ 1 against Δ > 1. Use the lower end of a two-sided 95% paired stratified interval. For a positive network interpretation the upper ends for MLU and normalized excess differences against both reference and incumbent must be at most 0.01 and 0.001 respectively. A simultaneous top-eight batch is a diagnostic, never the sole baseline.

**H2 · Is the exclusion correction useful?** On the controlled sensitivity subset, the corrected selector should yield lower exact restricted cost than its linear-only ablation on average. Compare matched optimal costs, bound tightness and verified coverage at a one-point tolerance. Coverage is the fraction with 100 max(0,U−L_out)/(C₀−F) ≤ 1 using a verified bound and a feasible U, counting unresolved as failures. Report balanced cases separately. To isolate tightness, also compare both bounds on the exact same frozen supports using the same feasible U. An improved bound with unchanged route quality is a certification result only. If verified coverage is below 50%, do not recommend the bound as a generally useful stopping test in that cohort. This is a prespecified descriptive threshold.

**H3 · Is apparent value sensitive to granularity?** Predict smaller candidate-minus-reference relief on finer units than on matched coarse units. Report the paired difference of those contrasts with uncertainty, preserving initial loads and pair totals, first under a count cap and then with moved volume controlled. Failure of the direction, or sensitivity to changing the hash alone, weakens a granularity mechanism. Synthetic subdivisions cannot identify actual individual connections.

**H4 · What can the backend add?** On identical supports quantify the maximum remaining improvement over the development-selected classical backend using exact restricted optima. For D = C₀−F > 0, the ceiling in relief points is 100(C_classical−C_S*)/D. With only a lower bound on C_S*, report an upper bound on this ceiling. Predict a ceiling ≤ 1 point in at least 90% of controlled primary-width cases. Count unresolved cases as failures for this descriptive criterion. A zero ceiling rules out better objective quality on that identical subproblem. A timing difference remains possible. No inference about quantum advantage follows from a large ceiling. If direct QPU access is available, separately measure how much of the ceiling is recovered at matched end-to-end budgets.

Only H1 is confirmatory. H2–H4 are prespecified mechanism checks. They cannot rescue an unsupported primary superiority claim by shifting the endpoint.

## How to interpret the outcome

| Outcome | Permitted conclusion |
|---|---|
| H1 clears its threshold and guardrails, with independent support against direct full-path algorithms | A useful improvement for the tested population and budget. Scope any transfer claim to the observed validation results. |
| Exact supports improve but scoring consumes the deadline | The selection carries useful information at a computation cost. No timely improvement has been shown. |
| Direct greedy exchange or local search matches the method | Report the residual benefit, costs and limits of the restricted method. A strong practical superiority claim fails. |
| The exact component solver leaves little room for annealing | Quantify solver headroom and physical encoding overhead. Avoid a speedup claim. |
| Gains appear only for unsplittable rack bundles | Restrict claims to modeled groups and report the aggregation sensitivity. |
| Uncertainty spans practically different outcomes or access limits external checks | Report an unresolved effect or a controlled-only study. Do not retune on held-out cases. |

A negative result needs a reproducible explanation and an informative boundary to justify a paper. The present evidence cannot establish acceptance or algorithm superiority.

## R3 exit and next boundary

Run `python3 research/r3/check_design.py` for the algebra and diagnostic checks. The current check covers 3,852 budget/support cases on 72 small algebraic arrays and all 136 development rows. It complements the proof. The complete solver-level test suite belongs in R4.

R4 should implement the independent load evaluator, exact references, path and change validity checks, component combination and strong classical controls before developing the proposed method in R5. R6 fixes comparator identity, actual sample count, tuned settings and hardware availability under the [evaluation rules](r3/evaluation.md). No later phase was run here.
