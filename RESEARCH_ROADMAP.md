# Research roadmap for data center routing and quantum annealing

**Status** · R0 planning, [R1 literature review](research/R1-literature-review.md), [R2 data feasibility](research/R2-data-feasibility.md) and [R3 study design](research/R3-protocol.md) are complete. R4 reference implementation and correctness is next. Main experiments and hardware evaluation remain pending.

The goal is a reproducible study with one defensible journal contribution. The thesis can cover the wider engineering process. The research stages below are separate from the original experiment directory names.

## R0 · Scope and research strategy

Under time and compute limits, when does annealing improve routing relative to strong classical methods? How much of any improvement comes from candidate selection, formulation, solving and local refinement? Revise the question as evidence accumulates.

| Decision | Current position |
|---|---|
| Local data | A Nepal site is optional. Record any differences from the approved proposal and funding terms. Avoid local deployment and economic claims without evidence. |
| Public data | Verify provenance, sampling, units, coverage and permissions. Separate measured demand from assumed topology. |
| Existing experiments | Preserve both as pilots. Test any reused components. Previously inspected inputs and seeds cannot serve as untouched tests. |
| Hardware | Record access feasibility in R1. Separate classical, hybrid and direct quantum processing unit (QPU) results. Without access, limit claims to formulation, classical performance and resource estimates. |
| Outcomes | Investigate where each method wins or fails. Choose the title and scope from the evidence. |

**Exit** · The dependencies, research boundaries and completion criteria are documented here.

## R1 · Literature and gap assessment

Compare DCN routing, classical optimization, binary quadratic formulations and annealing. Distinguish routing, scheduling and topology design. Look for work that could invalidate each candidate contribution.

**Deliverables** · [Review and recommendation](research/R1-literature-review.md), [evidence matrix](research/R1-evidence.md) and [search log](research/R1-search-log.csv).

**Exit** · Identify the closest prior results, a measurable difference, the strongest competing explanation and a test that could reject each candidate. Reframe weak claims.

## R2 · Data and topology feasibility

The [R2 decision](research/R2-data-feasibility.md) recommends conditional use of Facebook rack aggregates on a modeled four-spine network, a fat-tree sensitivity check, university packet excerpts and controlled workloads. Sampling, upstream permissions and endpoint mapping remain limited. Use relative weights and preserve observed aggregation levels.

**Deliverables** · [Source register and reproduction steps](research/r2/README.md), [versions and checksums](research/r2/sources.json), [loader](research/r2/workloads.py), [quality report](research/r2/quality.json), [controlled generator specification and test boundaries](research/R2-data-feasibility.md#data-boundaries).

**Exit** · Recreate at least one routing instance and identify every measured, inferred and assumed quantity. If a source fails, change source or narrow the question to theory and controlled benchmarks.

## R3 · Research question and evaluation design

Test whether bounding the cost of omitted moves improves selection under a shared deadline and change cap. Use controlled workloads for the primary inference and eligible public traces for external checks. Keep solver attribution separate from route selection.

**Deliverables** · [Protocol and hypotheses](research/R3-protocol.md), [development evidence](research/r3/evidence.md), [model and proof](research/r3/formulation.md), [evaluation rules](research/r3/evaluation.md) and [design constants](research/r3/design.json).

**Exit** · Specify interpretations for positive, negative and inconclusive evidence. Retain controller integration, emulation, QPU tests or cost analysis only where the question requires them.

## R4 · Correctness and reference implementation

Use hand cases, enumeration and an independent load calculator. Compare against exact solutions or valid bounds using identical paths and objectives. Test and decide whether to reuse, revise or replace each relevant pilot module. Establish fair ECMP, greedy with local search and direct route-move simulated annealing baselines.

**Deliverables** · Tested code, pinned environment, benchmark cases and per-run schema.

**Exit** · Match independent calculations on small cases. Distinguish invalid assignments from overload. Record incumbents and bounds at timeout. Reproduce a clean run.

## R5 · Contribution development

Build the chosen algorithm, model, bound or benchmark. Remove components individually to isolate the effects of selection, solving and refinement.

**Deliverables** · Prototype, pseudocode, assumptions, complexity, scope and failure cases.

**Exit** · Test the mechanism on examples and development data. Investigate null results. Return to R3 and record why if the question needs revision.

## R6 · Pilot and protocol freeze

Tune on development data. Measure runtime, memory, seed variation and instrumentation costs. Pilot any chosen QPU or emulation experiment. Distinguish independent instances from repeated solves. Use pilot variation and desired precision to choose sample sizes, accounting for temporal dependence.

**Deliverables** · Final settings, budgets, statistical plan, run manifest and tuning history.

**Exit** · Freeze metrics, methods, fallback and stopping rules before seeing test results. Adjust claims to actual hardware access.

## R7 · Main experiments

Run paired comparisons across held-out workloads, loads, scales and topologies. Record tuning, preprocessing, solution, decoding, refinement and total time. If applicable, record embeddings, chain breaks, sample feasibility and QPU access time. Verify paths and receiver measurements for emulation.

**Deliverables** · Versioned raw results, logs, timeouts, errors and missing runs.

**Exit** · Account for every planned comparison. Label changes after inspecting test results as exploratory.

## R8 · Analysis and independent verification

Report paired differences, effect sizes, confidence intervals, practical trade-offs, sensitivities and failure cases. Attribute changes to the appropriate stage. One team member should reproduce the other's main table in a clean environment.

**Deliverables** · Verified figures and tables, limitations, claim-to-evidence mapping and reproduction instructions.

**Exit** · Trace every abstract number to raw data. Remove or narrow unsupported conclusions.

## R9 · Thesis, paper and submission

Include pilot corrections and the complete method in the thesis. Focus the paper on the strongest result, alternatives and limitations. Check venue scope, recent papers, fees, data policy, authorship, funding, supervisor review and release permissions.

**Deliverables** · Thesis, manuscript, reproducibility package, cover letter and revision record.

**Exit** · Submit after team approval. Respond to each review with evidence and verify revisions. The journal decides acceptance.

## Working one stage at a time

Start with the current question and deliverables. At each boundary, update the status, links, decision and unresolved limitations. Record reasons for revisiting earlier decisions.

If Nepal data arrives later, verify permission and repeat the R2 checks. After protocol freeze, evaluate it separately as external validation if it remained untouched during tuning. Limit generalization to the observed setting.
