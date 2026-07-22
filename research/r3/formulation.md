# Model, exclusion bound and solver interface

[Study protocol](../R3-protocol.md) · [Evaluation rules](evaluation.md) · [Prior work and diagnostics](evidence.md)

## 1. Frozen snapshot

Let G = (V,E) be a directed fabric. Each full-duplex cable supplies two directed edges. Every capacity cₑ > 0 has the same units as the weights in that snapshot. The observed demand groups have source, destination, weight dᵢ > 0, legal simple equal-hop paths Pᵢ and incumbent pᵢ⁰ ∈ Pᵢ. A group travels on exactly one path. Parallel ports require distinct edge IDs unless the topology explicitly collapses them. Fixed, nonnegative background bₑ is disjoint from the modeled groups. Use zero for unobserved background in the primary replay. A group with only one route remains in the load.

Let Hₑₚ indicate path incidence. For binary choices zᵢₚ the full change-limited problem is

```text
minimize     C(z) = Σₑ (Lₑ(z)/cₑ)²
where        Lₑ(z) = bₑ + Σᵢ dᵢ Σₚ∈Pᵢ Hₑₚ zᵢₚ
subject to   Σₚ∈Pᵢ zᵢₚ = 1                       for every i
             Σᵢ (1 − zᵢₚᵢ⁰) ≤ B                  actual changed groups
             zᵢₚ ∈ {0,1}
```

B constrains differences between the final assignment and the incumbent. Internal search moves are hypothetical. A controller that installs intermediate moves would need a different budget. There is no safe transition claim. Capacities normalize the soft cost. Validity here means legal paths, indivisibility and a satisfied change cap. Record overload independently. A hard-capacity secondary model adds Lₑ ≤ cₑ and requires separate feasibility accounting. It cannot inherit a guaranteed incumbent fallback if the initial routing overloads links.

**Why this objective.** It penalizes concentration and gives an exact pair expansion. For a four-spine fabric with equal link capacities, zero fixed background and unrestricted two-hop choices, write Oᵣ and Iᵣ for total outgoing and incoming demand at rack r. Splitting every group equally over the four spines attains the Cauchy–Schwarz lower bound

```text
F = Σᵣ (Oᵣ² + Iᵣ²) / (4 c²).
C − F = Σₑ (uₑ − mean utilization of that rack direction)².
```

Each link belongs to one outgoing or incoming leaf bundle. Within each bundle the sum of utilizations is fixed, so expanding around the mean proves both statements. F is a fractional ideal. Unsplittable routing with B changes can leave a large irreducible gap. For q identical spines substitute q for 4. This formula assumes the stated model. On other fabrics use raw C and incumbent-relative change, as defined in the evaluation. Reducing C can increase peak utilization. See the [R1 counterexample](../R1-literature-review.md).

## 2. Common binary pool

For each movable group, supply one non-incumbent path pᵢ¹ by a frozen rule independent of the selector. Number the n movable groups. Let S be the subset visible to the backend, |S| ≤ K. Choose binary x with xᵢ = 0 outside S and Σ xᵢ ≤ B. A bit switches a group to its alternate. Let u be the incumbent utilization vector **including every group and the fixed background exactly once**. Define

```text
aₑᵢ = (dᵢ/cₑ)(Hₑ,pᵢ¹ − Hₑ,pᵢ⁰)       A = [a₁ … aₙ]
C(x) = ||u + Ax||²
     = C₀ + Σᵢ hᵢ xᵢ + Σᵢ<ⱼ Jᵢⱼ xᵢ xⱼ
hᵢ = 2 u·aᵢ + aᵢ·aᵢ                   Jᵢⱼ = 2 aᵢ·aⱼ
```

The last equality uses xᵢ² = xᵢ. Each unordered coupling is stored once. A symmetric matrix would store half off the diagonal. Shared old and new edges cancel. Positive interaction means a joint change delivers less relief than adding individual gains. Negative interaction increases joint relief. The score for adding i to a tentative set T is hᵢ + Σⱼ∈T Jᵢⱼ. Recompute it from link loads without forming a dense graph.

**Example of a conflict.** Parallel links of capacity 10 carry 10 and 4 units. Two distinct groups of weight 4 can each leave the first link for the second. Each alone changes cost from 1.16 to 1.00. Both together give loads (2,12), cost 1.48 and interaction +0.64. An optimizer may keep either bit zero. A shortlist filled with similar moves can waste space even when its internal optimizer is perfect.

## 3. How much could an omitted group matter?

The candidate contribution is a computable upper bound on lost objective quality when limiting the pool to S, coupled with a rule for spending spare slots. It adapts [convex lower bounds and variable screening](evidence.md). The following derivation applies to the common binary pool, with at most B changes and B ≥ 1. It makes no assumption about the signs of J.

For a possible forced change i, let Cᵢ* be the lowest feasible pool cost among assignments with xᵢ = 1. We construct a lower bound Lᵢ. For any vector y on the directed links, set gⱼ = 2 y·aⱼ. Completing the square gives the identity

```text
C(x) = 2 y·u − ||y||² + Σⱼ gⱼ xⱼ + ||u − y + Ax||².
```

Define lowₘ(v) as the sum of at most m strictly negative entries, starting with the smallest. Define highₘ(v) as the sum of at most m strictly positive entries, starting with the largest. Either sum is zero if no entry qualifies. Let m = B−1 and use only indices j ≠ i in these sums.

```text
linearᵢ(y) = 2 y·u − ||y||² + gᵢ + lowₘ(g₋ᵢ)
rₑᵢ(y) = uₑ − yₑ + aₑᵢ
loₑᵢ = lowₘ((aₑⱼ)ⱼ≠ᵢ)                 hiₑᵢ = highₘ((aₑⱼ)ⱼ≠ᵢ)
Iₑᵢ(y) = [rₑᵢ(y) + loₑᵢ, rₑᵢ(y) + hiₑᵢ]
Dₑᵢ(y) = distance from zero to Iₑᵢ(y)
Lᵢ = max {0, max over y in Y of [linearᵢ(y) + Σₑ Dₑᵢ(y)²]}.
```

**Proof.** Every feasible completion containing i selects at most m other indices. Its linear term is bounded below by choosing the most negative remaining entries. On each link, the sum of the remaining changes lies in the stated interval after adding the residual. Its squared residual is at least the squared distance to zero. Different links and the linear term may attain their minima at different completions. Each inequality holds for every completion, so their sum remains a lower bound. Maximizing valid bounds and including zero preserves validity. Hence Lᵢ ≤ Cᵢ*. For B=1 every interval is a point and the bound is exact. For larger budgets intervals may include zero on every link. The method must report looseness.

### Outside-set guarantee

Let C_pool* be the optimal budgeted cost in the common pool and C_S* the optimum with all bits outside S fixed at zero. Define L_out = minᵢ∉S Lᵢ, with +∞ for an empty complement. For any feasible restricted solution of cost U,

```text
min(C_S*, L_out) ≤ C_pool* ≤ C_S* ≤ U
0 ≤ C_S* − C_pool* ≤ max(0, U − L_out).
```

Every feasible assignment either lies in S or changes an outside group, which proves the first line. The second follows by subtraction. A feasible U ≤ L_out proves the support contains a pool optimum. It does not certify the computed assignment unless its restricted optimality is also established. With a valid restricted lower bound L_S, a total pool-gap upper bound is U − min(L_S,L_out). An individual Lᵢ ≥ U rules out a **strict** improvement containing i, allowing ties. An inconclusive certificate is not evidence of a bad selection.

These statements exclude unoffered paths, changed alternative rules, deployment costs and any solution outside the modeled snapshot. In particular an exact pool optimum can still be a poor full-path solution. For rational inputs use exact arithmetic on tiny checks. In large cases report certified values only with outward-rounded interval bounds or a verified enclosing error. Round lower bounds downward and feasible upper bounds upward. Label ordinary floating-point differences as estimates, treat ambiguous signs as unresolved and omit no unresolved cases from coverage denominators.

## 4. Proposed selection rule for R5

Use the descriptive name **greedy selection with exclusion bounds**. Width K controls how many decisions the backend sees. Set B = 8 and K = 16 in the main test. Use min(B,n) and min(K,n) on smaller pools. Empty pools return the incumbent. For K = B the selector can expose only the greedy picks when it fills the budget. That condition is a negative control for the value of extra slots.

1. Build a feasible anchor G from the empty change set. Repeatedly append the as-yet unchosen group with most negative exact incremental cost, stopping when no strict improvement remains or B picks have been made. Never change the offered alternatives. Save G as an anytime solution.
2. Use the incumbent u, the load u + A1_G and the following three fractional load vectors as Y. Start at z = 0. At each step compute g = 2Aᵀ(u + Az), set v to the indicator of the B most negative entries (or fewer if needed), and minimize C(z + α(v−z)) over 0 ≤ α ≤ 1 using the squared norm. The step is α = clip(−(u+Az)·p / ||p||², 0, 1) for p = A(v−z). Use zero if p = 0. Update z and add u + Az to Y. Fractional vectors are reference points only. They are never forwarded. Three steps are a fixed computational choice, without any convergence claim.
3. Compute Lᵢ for groups outside G using that fixed Y. Retain G and fill up to K with the smallest Lᵢ, then smaller hᵢ, then canonical group ID. Use that ID for ties throughout. Keep the same number of variables as controls even if a group can be safely screened. Record possible exclusions separately.
4. Solve the restricted problem and preserve the best feasible answer including G. Save the support and the bound L_out before backend selection. For a timed run, failure to finish a step returns the best already validated assignment, including the unchanged incumbent.

**What the ranking guarantees.** With G, Y and K fixed, taking the smallest bounds maximizes the minimum bound among omitted groups. Swapping a retained larger bound with an omitted smaller one cannot decrease that minimum. The same ordering minimizes max(0, C(G) − L_out). This is a guarantee about the *upper bound* computed with a common feasible anchor. The actual restricted optimum may favor a different set. The empirical question is whether this ordering beats a strong exchange-based choice.

**Cost.** Let M be the number of nonzero entries of A. Build sparse moves and update the greedy anchor by at most B scans. For an anchor y, store the B most negative and B most positive contributions per edge and the B smallest negative linear coefficients, with indices. Prefix sums and the extra entry permit a leave-one-out sum. First compute residual distances with no forced column, using m remaining slots. For each forced i, replace only terms on the support of aᵢ. This avoids n full edge scans and all n² pair scores. With bounded heaps the work is O(B(M+n) + |Y|[(M+n) log(B+1) + |E|] + n log(K+1)) plus path construction, ID ordering and the restricted solve. Space can be O(M+n+|E|) by storing only present extrema and processing one anchor at a time. A naive implementation must report its actual cost. The bound is for the sparse procedure.

## 5. Exact reference and annealing formulation

**Component reference.** On S, form a graph using nonzero J before imposing cardinality. Connect uncertain edges conservatively. In each connected component H, enumerate assignments and tabulate the minimum change in cost f_H(t) for every count t ≤ B. Combine components by the recurrence D_new(b) = min_{0≤t≤b} [D_old(b−t) + f_H(t)] with D(0)=0 and other counts initially infinite. Take C₀ + min_{b≤B} D(b) and retain backpointers. This is exact because no objective term crosses components and only counts couple them. Never optimize components independently with a separate B each. The state count before convolution is at most Σ_H 2^|H|. Compare with direct enumeration of Σ_{j=0}^B binomial(K,j), equal to 39,203 at K=16 and B=8. Report overhead and the largest component even if decomposition loses.

**QUBO.** When B < |S| use a nonnegative integer slack s = Σₜ 2ᵗ bₜ with ceil(log₂(B+1)) bits. Minimize

```text
E(x,b) = Σᵢ hᵢ xᵢ + Σᵢ<ⱼ Jᵢⱼ xᵢ xⱼ + λ(Σᵢ xᵢ + s − B)².
```

No slack is needed when B ≥ |S|. Under the primary settings there are 16 route bits and four slack bits. With W = Σ|hᵢ| + Σ|Jᵢⱼ| on S, set λ = 2W for W > 0, otherwise use 1. The zero-move solution has translatable slack and energy zero including the penalty constant. Every violation costs at least λ − W > 0. This proves ground-state validity in exact arithmetic. It gives no guarantee of finding a valid sample or resolving small coefficients on hardware. Count nonzero couplers before and after adding the penalty. Report coefficient range and encoding violations even when the decoded route count is legal. Prefer the constrained reference for scoring.

**Attribution.** On tractable cases compute C_all* (all declared paths, unlimited changes), C_B* (all paths, capped), C_pool*, C_S*, and cost C_run from a feasible backend restricted to S. Successive differences telescope to C_run − C_all*. They measure change restriction, alternate restriction, selection and backend loss in that order. Use the same objective throughout. For adjacent optimum intervals [l₁,u₁], [l₂,u₂] in nested order, the gap lies in [max(0,l₂−u₁), u₂−l₁]. A negative upper endpoint signals a validation failure. For any two supports with identical pool and budget, their optimal-cost difference equals their difference in selection losses **even when the pool optimum is unknown**. Unrestricted refinement is a separate outcome. Report fallback and timeouts separately.
