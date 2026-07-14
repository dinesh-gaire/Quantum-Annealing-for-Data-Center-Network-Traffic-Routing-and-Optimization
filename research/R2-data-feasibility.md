# R2 · Choosing traffic data and a fabric for limited rerouting

**Decision, 22 December 2026** · Use the processed Facebook Cluster A traffic on a modeled 155-leaf, four-spine fabric as the primary **rack-group** study, conditional on provenance and use checks. Pair this with a finer-grained UNI1 replay and a controlled generator. Use a k=18 fat-tree as the main topology sensitivity check. Keep the measured UNI1 adjacency as a smaller secondary control.

[Roadmap](../RESEARCH_ROADMAP.md) · [R1 question](R1-literature-review.md) · [Source register and reproduction](r2/README.md) · [Pinned inputs](r2/sources.json) · [Quality report](r2/quality.json)

## What R2 changes about the question

There is enough information to study selection under a change budget without waiting for a Nepal site. **None of the audited sources jointly establishes the complete demand matrix, true per-connection placement, active forwarding routes and physical capacities of one production fabric.** The defensible scope is offline, trace-informed routing on specified networks. A pair of racks can represent many transport connections. Making it indivisible represents a controllable bundle, which requires explicit justification and a finer-grained comparison.

The strongest warning concerns the two-move example in R1. Pairs that improve the cost only together exist, yet they usually offer much less immediate relief than the best single move at a hashed starting assignment. Treat this case as a diagnostic. For R3, consider **whether including signed interactions changes the quality of a limited selection beyond strong marginal choices**, including conflicts among individually attractive changes. A repeated search near a local optimum is a distinct possible setting. Its value has not been measured. If the effect remains negligible after costs, prioritize the granularity and loss-attribution questions from R1.

## 1. Which workload answers which question?

| Priority | Evidence | What the data support | Main limitation |
|---|---|---|---|
| Primary, conditional | [FastReChain's Facebook cluster A derivative](https://github.com/Jelefy/FastReChainEval/tree/fc486506e53e7e1b0a05b6c4bd2a3978110de543) | Directional, time-indexed rack-pair weights. Preserve the source and destination rack labels. | No individual flows, original time unit, sampling denominator, original topology or verified upstream reuse grant. |
| Essential granularity check | [Benson UNI1](https://pages.cs.wisc.edu/~tbenson/IMC10_Data.html) | Directional TCP/UDP five-tuple groups per second from published packet excerpts. Compare coarse and fine groups under matched weights. | One observed part of a network. Host-to-rack placement is assumed. Some traffic can be external. |
| Secondary workload | [Benson UNI2](https://pages.cs.wisc.edu/~tbenson/IMC10_Data.html) | Additional tuple-weight replay with a different protocol mix. | Short UDP-heavy development range. Incomplete connectivity in the published graph after border exclusion. |
| Controlled evidence | Generator specified below, informed by [FabricEval](https://shuoshuc.github.io/FabricEval/docs/tm/) | Known ground truth, traffic concentration, asymmetric links, exact tests and negative controls. | Computational model with no measured production performance. |
| Optional stress test | [Coflow benchmark](https://github.com/coflow/coflow-benchmark) | Correlated rack-level shuffle arrivals and sizes. | Synthesized from application data. Requires assumptions for per-sender volumes and concurrent active traffic. |

The [full register](r2/README.md) also evaluates Millisampler, Alibaba, Azure, FabricEval and Internet traces. A reproducible public benchmark can stand on its own if the claims stay within these limits. If the Facebook derivative cannot be used or its provenance remains too uncertain, use the controlled benchmark as the main evidence with permitted university excerpts as a granularity check. Remove production-generalization claims. If the question must be about individual routable connections, reverse the emphasis immediately and treat the Facebook aggregates solely as a coarse sensitivity case.

## 2. What was actually downloaded and checked?

### Facebook rack records

The [metadata](https://github.com/Jelefy/FastReChainEval/blob/fc486506e53e7e1b0a05b6c4bd2a3978110de543/data/fb24/fb24_A.json) describe 47,667,804 records, 155 rack labels and a maximum relative timestamp of 86,881. The 802,386,692-byte file size comes from the LFS pointer and HTTP range response. **Only the first 16 MiB were downloaded.** Counts below come from the first 1,800 ticks in that prefix. They are distinct from metadata for the entire file.

| Development check | Result |
|---|---:|
| Complete records analyzed | 854,918 |
| Rack IDs observed | 152 of 155 declared |
| Distinct directed inter-rack pairs over the range | 11,274 |
| Sum of recorded lengths | 662,872,794 |
| Same-rack weight excluded from routing | 10,526 |
| Minimum and maximum length | 60 and 64,332 |
| Records over 9,000 | 1,999 |
| Empty timestamp values | 1, 2, 5, 9 |
| Active pairs per 60-tick window, minimum / median / maximum | 1,147 / 9,625.5 / 9,729 |

[Window coverage](r2/coverage.csv) shows an unusual start. The first window contains 1,290 records and the median contains 31,386. There is no evidence identifying the cause of this ramp. Keep it in the development audit and avoid using it to estimate typical load. An empty tick can represent silence or a missing observation. No missing records were imputed.

The [converter](https://github.com/Jelefy/FastReChainEval/blob/fc486506e53e7e1b0a05b6c4bd2a3978110de543/src/FB24RawDataProcessor.cpp) preserves only four fields and produces relative timestamps. The original [data portal](https://trace-collection.net/dc-traces/) was inaccessible during this audit. Use timestamp **ticks** and **recorded length weights**. Neither measured Gbps nor exact physical packet sizes can be inferred. The records above 9,000 contribute about 4.8% of weight. As a diagnostic, capping each at 9,000 changes the 20 heaviest pairs, with only 9–20 common members across the windows. Keep raw weights as the reference and report sensitivity to the tail. The cap has no status as a verified MTU.

### University packets, SNMP and the coflow fallback

The [Benson release](https://pages.cs.wisc.edu/~tbenson/IMC10_Data.html) and [measurement paper](https://pages.cs.wisc.edu/~tbenson/papers/Benson-IMC10.pdf) describe anonymized excerpts and limited switch observations. The release and paper use different site labels. Use the release filenames for these results. Avoid assigning precise capture switches or host placement from the paper alone.

| First 2 MiB of compressed PCAP archive | UNI1 | UNI2 |
|---|---:|---:|
| Complete records parsed | 100,743 | 148,793 |
| Span in seconds | 37.158 | 11.061 |
| Interior one-second bins | 36 | 10 |
| Parsed IPv4 TCP / UDP records | 63,445 / 12,706 | 71 / 147,118 |
| Capture shorter than original frame | 82,327 | 147,832 |
| Timestamp reversals | 0 | 1 |

Weights use original frame lengths for eligible records. Partial capture affects available header data and does not imply packet loss. No attempt was made to recover real identities. Endpoint placement on 18 leaves is a deterministic modeling assumption. This replay does not reconstruct actual UNI1 or UNI2 traffic across their switches.

The UNI1 SQL prefix exposes time, device, interface and directional measurements. The inspected insert lacks a link speed and origin–destination fields. It cannot identify routing demands uniquely. The complete coflow file parses as 526 jobs, 150 ports, 10,753 mapper entries and 10,609 reducer entries. Arrivals range from 0 to 3,629,235 ms, so use the actual timestamps. Equal division among mappers would be a synthetic traffic rule. It cannot recover original network flows.

## 3. Topology choice

| Fabric | Structure verified or constructed | Why keep or reject it |
|---|---|---|
| **155 leaves × 4 spines** | 159 logical switches, 620 bidirectional adjacencies, 1,240 directed links, four equal-hop paths per inter-rack pair. | Direct rack identity, no arbitrary pod assignment and transparent interaction accounting. Spines represent logical switching capacity. No physical 155-port switch or hardware implementation is inferred. |
| **k=18 fat-tree** | 18 pods, 162 leaves, 162 aggregation switches, 81 cores, 2,916 bidirectional fabric links. Seven spare leaves. Nine shortest routes within a pod and 81 between pods. | Adds multi-stage contention. Smallest even k with k²/2 ≥ 155. Initial ID-order placement gives 613 within-pod and 11,322 cross-pod unordered pairs among 155 assigned racks. Vary the mapping because rack numbering has no verified locality. |
| **UNI1 published adjacency** | 82 rows, 43 unique port pairs, 39 internal after excluding borders. 18 edge labels, two cores and two additional parallel connections. | All 153 unordered edge pairs have multiple physical shortest-path candidates. Counts are 120 with two, 32 with three and one with five. The logical control keeps one adjacency per core and leaf, with equal capacity. Active port state is unknown. |
| UNI2 published adjacency | 34 edge labels and 32 internal port pairs. Of 561 unordered edge pairs, 255 lack a path, 305 have one and one has two under the stated interpretation. | Exclude from the primary path-choice study. The file includes ambiguous interface labels. This does not diagnose the actual network. |
| PRV1 published adjacency | 49 edge labels, 118 internal port pairs, 22 extra parallel connections. 117 unordered edge pairs have a single shortest path. | Optional irregular topology. No matched public PCAP at the source. |
| [Existing 46-node pilot](../experiments/phase2-gidc-scale-46-node-dcn/topology_config.py) | Eight racks and assumed link rates. | Retain for regression only. Mapping 155 rack IDs onto eight changes concentration. Avoid identifying it as a measured Nepal site. |

The four-way design is motivated by [Meta's fabric description](https://engineering.fb.com/2014/11/14/production-engineering/introducing-data-center-fabric-the-next-generation-facebook-data-center-network/), which describes 48-rack pods and four fabric switches. Our two-stage graph abstracts away the pods. The secondary graph follows the [Al-Fares et al. k-ary construction](https://cs538.github.io/readings/alfares08.pdf). Both exclude host access links. The measured traffic derivative supplies neither layout.

### Reconstructed example

The loader writes `research/r2/local/instance.json`. It contains 1,147 rack-group demands in [0, 60), inter-rack weight 962,004 and a common capacity of 13,026.25 weight units per direction per window. To set the scale, take the largest total inbound or outbound rack weight and divide it by 4 × 0.8. This makes the busiest aggregate leaf direction 80% loaded across four links. A single link can still exceed capacity. This is a normalized example. Scaling every capacity equally rescales squared costs without changing their ranking in the soft objective. Varying uniform load alone cannot demonstrate a change in optimal routing under that objective.

- **Observed in the derivative** · Relative times, length field and ordered rack IDs.
- **Computed** · Window totals, group weights, concentrated demand and path counts under the model.
- **Assumed** · Indivisibility, topology, capacities, path choice, zero unobserved background in this replay and availability of the window's realized traffic.
- **Unknown** · Real routes, host placement, time and sampling calibration, cross-cluster load, other missing traffic, packet delays and deployment behavior.

The first 60 ticks serve as a small reconstruction check. The [quality report](r2/quality.json) records its SHA-256. A second download in an empty cache reproduced the same 14 input digests and a byte-identical routing instance.

## 4. Is the R1 mechanism observable?

For each group a deterministic hash selects one initial path and one different equal-hop alternative. All remaining groups stay fixed when a move is scored. For a route change let a be its signed link-weight change and L the initial directed load. Its individual cost change is 2L·a + a·a. The joint cost change adds the two individual changes and 2a·b. Equal link capacities make the signs identical to those from squared normalized utilization. Counts and gains are calculated in integer squared-weight units. Raw magnitudes are comparable only within an instance. An inverted list of changed links skips disjoint pairs whose interaction is zero.

A **joint-only improvement** means neither move alone strictly lowers the cost and both together strictly lower it. A zero individual change is allowed. Compare the largest such gain against the best single change from the same candidate pool. This intentionally gives the pair two changes. It measures potential at the starting assignment, without optimizing a route set.

| Development replay | Window × seed observations | With any joint-only improvement | Median qualifying pairs | Best such pair beats best single |
|---|---:|---:|---:|---:|
| Facebook, leaf–spine | 30 × 3 | 90/90 | 163.5 | **0/90** |
| Facebook, fat-tree | 30 × 3 | 90/90 | 118 | **1/90** |
| UNI1 tuple weights, 18 leaves × 4 spines | 36 × 1 | 32/36 | 2.5 | 2/36 |
| UNI2 tuple weights, 18 leaves × 4 spines | 10 × 1 | 10/10 | 3 | 1/10 |
| UNI1 tuple weights, two logical core choices | 36 × 1 | 33/36 | 3 | 0/36 |

Sources are the [per-window diagnostics](r2/diagnostics.csv) and [logical UNI1 replay](r2/uni1.csv). Across the 90 Facebook leaf–spine observations, 15,050 of 3,823,111,581 possible pairs qualified, about 3.94 per million. The median ratio of the best joint-only gain to the best single gain was 0.139. The corresponding fat-tree ratio was 0.129. The different path lengths, degrees and mappings mean this is not a controlled ranking of topologies.

**Interpretation.** Finding a counterexample to single-move screening is easy here. Its impact on a practical selection is uncertain. At the starting assignments there are many individually beneficial moves. Two of them may also compete for the same link. The current check neither measures the selection gap of a specific heuristic nor establishes that pairs are unimportant after refinement. It tests one alternative per group, a soft squared objective and fixed hash choices. No quantum or classical optimizer was benchmarked. Seeds reuse the same demand observations and adjacent windows may be dependent.

**Grouping check.** In [a separate replay](r2/aggregation.csv), each tuple and its rack aggregate share the same initial and alternate route. Inter-leaf weight and initial loads are identical by construction. Changing the unit from a tuple to a rack pair changes which subsets can move. On UNI1, windows containing a joint-only improvement change from 20/36 to 33/36. On UNI2 they change from 7/10 to 8/10. These counts use a different hash key than the first table. They show sensitivity inside this assumed placement. They cannot quantify real production bias or prove a solver ranking reversal.

## 5. Controlled generator specification

This specifies the workload family for subsequent phases. R2 implements the trace readers and topology checks. The main benchmark generator and solvers remain future work.

1. **Graph.** Generate a full-duplex leaf–spine with 4, 8, 18 or 155 leaves and 2 or 4 spines. Use a k=4, 6 or 18 fat-tree for multi-stage checks. Keep directed edges separate. Save all route IDs and link capacities. Include a symmetric graph, one deterministic half-capacity uplink and one missing uplink with connectivity checked. Record any pair with only one path.
2. **Demand matrix.** Give each rack outgoing and incoming strengths. Use all ones for uniform traffic, independent lognormal strengths with log mean 0 and log standard deviation 1 for skew, and multiply the first destination strength by 8 for a hotspot. For distinct i,j use the product of outgoing i and incoming j. Keep each pair independently with probability 0.2 or 1, resampling an empty matrix. Normalize retained mass to one. Add a permutation workload by connecting i to (i+1) modulo the rack count. These are explicit synthetic choices.
3. **Resolution.** For each retained pair use one, four or sixteen groups. Divide mass equally or proportionally to independent positive exponential draws normalized within each pair. Preserve per-pair totals. Include matched-path and independently hashed versions. Never describe artificial subgroups as sampled connections.
4. **Load.** With unit-capacity links, compute the maximum over each rack's outgoing and incoming demand divided by corresponding incident capacity. Scale all weights to bring that maximum to 0.5, 0.8 or 1.1. Vary traffic shape and asymmetry separately. The 1.1 case can be infeasible under hard constraints and is an overload control. Use the same scaling across methods.
5. **Checks.** Include a disjoint-path case with zero cross terms, the two-link example from R1, a shared-link conflict and a small case with an enumerable solution. Log source, seed, RNG implementation, topology, mapping, demand groups, path pool and all assumptions. These cases are controls and must remain separate from representative workloads.

## Data boundaries

| Data | Development and exclusion | Reserved for future evaluation |
|---|---|---|
| Facebook derivative | All observations in the 16 MiB prefix are development-only, including previously seen pilot data and unused partial records through tick 2,232. The audited windows cover [0, 1800). | Keep [0, 43200) for development. Leave [43200, 57600) as a buffer. Reserve [57600, 82800) as a candidate chronological test range. Quarantine the remaining tail. No test rows were inspected in R2. Verify coverage and eligibility under a prespecified rule before use. |
| UNI1 / UNI2 | Treat the entire first archive member per site as development-only, including portions outside the inspected ranges. | Use a separate later member only if timestamps do not overlap and provenance permits use. Otherwise these samples are supporting development evidence only. No independence between nearby time bins is assumed. |
| Coflow and CDP | Entire coflow file and all three topology files have been inspected. | No untouched claim for these inputs. A new placement of the same data is a sensitivity case. |
| Controlled workloads | Development seed IDs 0–999. Existing pilot instances and reused inputs remain exploratory. | Reserve IDs 10000–19999 and new generated instances. Keep workloads, placements and solver repetitions distinct. Determine actual sampling in R3–R6. |
| Nepal site | Optional and currently unavailable. | If obtained with permission after protocol freeze, keep a separate site validation set. |

The ranges use relative ticks. Their completeness, representativeness and independence have not been established. A future data quality check should be independent of method outcomes. If a reserved source fails, record the failure and use the fallback. Never silently select windows by which solver wins.

## Exit decision

R2 meets its feasibility goal. One deterministic instance was recreated from a second download. Source versions, byte ranges, hashes, measured limitations, a topology audit, development diagnostics and future boundaries are recorded. Open issues are upstream data terms, unknown temporal calibration, incomplete observation, assumed placement, the artificial indivisibility of aggregates and whether interaction effects justify their cost. R3 can now decide the decision unit, objective, strongest baselines and falsification criteria. No R3 protocol has been frozen.
