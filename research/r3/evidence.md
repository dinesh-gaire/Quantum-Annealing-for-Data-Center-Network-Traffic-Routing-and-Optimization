# R3 evidence and design choices

[Study protocol](../R3-protocol.md) · [R1 matrix](../R1-evidence.md) · [R2 audit](../R2-data-feasibility.md) · [24 targeted follow-up queries](search.csv)

## What needed another check

R1 identified competing approaches but left their relative importance open. R2 tested moves that help only together. That diagnostic misses interference between individually beneficial moves, and it counts all pairs equally. A selector sees a small, deliberately biased set of high-scoring moves. It can have a very different interaction structure.

**Close prior work found during R3.** [Guo and Ke, arXiv:2609.32627](https://arxiv.org/pdf/2609.32627), §§3.6–3.9 and 4.3, is a particularly important methodological precedent. Their traffic-zone partitioning preprint derives a flip objective, seeds with pair quality, rewards negative couplings when growing a subset and compares backends on replayed selections. It brackets improvement **inside** the chosen subset. Their device experiment uses a digitized optimizer on IBM hardware. Treat it as a selection precedent, with no inference about D-Wave performance. The study removes any basis for presenting coupling-aware subset selection, inside-subset bounds or backend replay alone as novel.

| Other evidence | Consequence for this study |
|---|---|
| [Hedera](https://static.usenix.org/events/nsdi10/tech/full_papers/al-fares.pdf), [DEFO Fig. 6](https://sites.uclouvain.be/defo/files/papers/Har2015Sigcomm.pdf) and [CFR-RL](https://arxiv.org/abs/2004.11986) | Include direct path search, hotspot selection, large neighborhood resets and displacement budgets. Distinguish integer single routes from splittable LP routing. |
| [Okada et al., Fig. 2b](https://arxiv.org/abs/1906.07385) and [Goudet et al., two-flip search](https://doi.org/10.1016/j.cor.2024.106684) | Incumbent versus one alternative and scoring pairs are established. Test adaptive classical exchanges before crediting a binary backend. |
| [Yamashita and Tanaka, arXiv:2607.05014](https://arxiv.org/pdf/2607.05014), vehicle routing, and [de Araújo and Faria, arXiv:2606.29647](https://arxiv.org/pdf/2606.29647), stochastic frontier selection | Equal variable counts can conceal different structures. Report connectivity before and after enforcing the change cap. Neither preprint is a DCN hardware result. |
| [Jaggi, §2](https://proceedings.mlr.press/v28/jaggi13.pdf), [Atamtürk and Gómez](https://arxiv.org/abs/2004.08773), [Lewis and Glover, Rules 1–2](https://leeds-faculty.colorado.edu/glover/494%20-%20QUBO%20Preprocessing%20Theory%20and%20Analysis.pdf) | Linear minorants, conditional screening and reduction of binary problems have precedents. The proposed bound adds a per-link interval after forcing one reroute and uses the resulting outside-set bound to allocate a fixed width. Prove it directly. Test the incremental value of that correction. |
| [Chiesa et al., §§VI–VII](https://marchiesa.bitbucket.io/docs/chiesa/papers/2017-te-ecmp-ton.pdf), [MicroTE](https://pages.cs.wisc.edu/~akella/papers/microte.pdf) | Results depend on splitting permissions and information availability. Match initial loads in granularity checks and label the snapshots as offline. |
| [Bucher et al.](https://arxiv.org/abs/2405.07624), [provider timing](https://docs.dwavequantum.com/en/latest/quantum_research/operation_timing.html) and [embedding guidance](https://docs.dwavequantum.com/en/latest/quantum_research/embedding_guidance.html) | Report time to a validated answer, preparation, service and physical costs. Penalizing a cardinality constraint can make an otherwise sparse graph dense. |
| [Kreiss and Lahiri, Bootstrap Methods for Time Series](https://www.kevinsheppard.com/files/teaching/mfe/advanced-econometrics/Kreiss_and_lahiri.pdf) | Adjacent windows are dependent. A block interval needs assumptions about the source process. A single trace is never a set of independent data centers. |

**Access and priority limits.** The [EfficientTE preview](https://doi.org/10.1016/j.comnet.2024.110220) describes selective routing on critical links. The [Ali et al. abstract and data statement](https://link.springer.com/article/10.1007/s11128-024-04518-3) describe integer multicommodity flow. The [Engel et al. record](https://doi.org/10.1109/NOMS54207.2022.9789782) identifies digital annealing for segment routing. A renewed public search did not verify their complete methods. No priority claim rests on their omissions. Before submission recheck these works, the publication status of the recent preprints and independent formulations of the bound. Keep the study framed as a testable design if that review remains incomplete.

## Development-only diagnostic

Run `python3 research/r3/development.py` from the project root with the verified [R2 cache](../r2/README.md). The script uses the same leaf–spine paths, alternative hash and seed schedule as R2. It reads only the existing development prefixes and writes [development.csv](development.csv). No future evaluation seeds or test windows are used. This analysis informed the research design, so it cannot confirm the hypotheses.

For each snapshot take the 16 smallest individual cost changes h, breaking ties lexically by the string form of the group ID. On the first eight strictly improving moves T compute the additive prediction P = −Σ hᵢ and simultaneous gain G from independently reloading every affected link. Verify P − G = Σ Jᵢⱼ over distinct unordered pairs in T. In the CSV the positive part of this sum is conflict_cost and the magnitude of the negative part is complementary_gain, accumulated term by term. In these constant-capacity graphs the shared utilization denominator cancels in ratios. A positive J means lost benefit, including diminishing returns when two moves leave the same link. The diagnostic forces the batch once. No optimizing selector or backend is evaluated.

| Source | Cases | Cases with a conflict | Median (P − G)/P | Cases with G < 0 | Median largest component among 16 |
|---|---:|---:|---:|---:|---:|
| Facebook derivative | 30 windows × 3 hashes | 90/90 | 23.42% | 0 | 7 |
| UNI1 replay | 36 windows × 1 hash | 36/36 | 60.07% | 2 | 11.5 |
| UNI2 replay | 10 windows × 1 hash | 10/10 | 51.71% | 0 | 10 |

All cases had eight improving choices. The Facebook batches contained a median of four positive interactions and zero negative interactions in every batch. For example, in the first window with hash 0 the additive gain was 904,085,536 squared weight units and the actual simultaneous gain was 495,496,752. The difference is 408,588,784. This window is atypical. The table reports medians of per-case ratios across the full development slice. **A 23.42% prediction error relative to predicted relief is not a measured performance gain or a lower bound on what a new algorithm will recover.** Recomputed greedy choices could remove most of it.

With an edge for each nonzero J on the 16 variables before budget encoding, all 90 Facebook supports were disconnected. The median number of connected components was seven. The median sum of component state counts was 146, compared with 65,536 bit strings for 16 unrestricted bits. These are state counts, excluding the cost of finding components and combining cardinality tables. They say nothing about wall time or larger supports. A component-aware exact baseline is essential.

## Reading these results with R2

- R2 observed 15,050 pairs that help only together among 3,823,111,581 possibilities in the Facebook leaf–spine replay. Their best gain exceeded the best single gain in zero of 90 cases. They remain a diagnostic near local optima.
- The 20/36 versus 33/36 UNI1 comparison used shared paths for all constituent tuples. It motivates paired granularity tests. Combining those numbers with the differently hashed table above would confound the question.
- The early ramp, heavy length tail, absence of documented FB sampling calibration, conditional use rights and limited university observation points constrain the scope of the evidence. Controlled workloads provide independent replication units. The public traces provide separate checks against those assumptions.
- A new method must beat an adaptive baseline that reprices moves after each tentative reroute. Comparing only against simultaneous top-eight changes would exaggerate the value of explicit interactions.
