# dcn_solvers.py   (Architecture layer 4: solver layer)
# -----------------------------------------------------------------------------
# One QUBO, three solvers:
#   solve_sa      : D-Wave 'neal' simulated annealing (primary, unlimited, local)
#   solve_gurobi  : exact convex MIQP with the same candidate paths (benchmark);
#                   skipped automatically if gurobipy / a licence is missing
#   solve_qpu     : D-Wave Leap QPU through minor embedding (needs an API token)
# plus estimate_embedding(), which measures the physical-qubit cost of the QUBO
# on the Pegasus topology offline, without any QPU access.
# -----------------------------------------------------------------------------

import time
import numpy as np
from collections import defaultdict


def decode(sample, qubo, cands):
    """Binary sample -> (routing, feasible, choice). Infeasible flows -> path 0."""
    per_flow = defaultdict(list)
    for (fid, pidx), v in qubo['var_index'].items():
        if sample[v] == 1:
            per_flow[fid].append(pidx)
    routing, choice, feasible = {}, {}, True
    for fid in cands:
        sel = per_flow.get(fid, [])
        if len(sel) == 1:
            pidx = sel[0]
        else:
            feasible = False
            pidx = sel[0] if sel else 0          # documented repair rule
        routing[fid] = cands[fid][pidx]
        choice[fid] = pidx
    return routing, feasible, choice


def solve_sa(qubo, cands, num_reads=500, num_sweeps=1000, seed=0):
    import neal
    t0 = time.perf_counter()
    ss = neal.SimulatedAnnealingSampler().sample_qubo(
        qubo['Q_dict'], num_reads=num_reads, num_sweeps=num_sweeps, seed=seed)
    elapsed = time.perf_counter() - t0

    best, n_feas, n_all = None, 0, 0
    for sample, energy, occ in ss.data(['sample', 'energy', 'num_occurrences']):
        routing, feas, choice = decode(sample, qubo, cands)
        n_all += occ
        if feas:
            n_feas += occ
            if best is None:                     # data() is sorted by energy
                best = (routing, energy, choice)
    used_repair = best is None
    if used_repair:
        sample, energy, _ = next(ss.data(['sample', 'energy', 'num_occurrences']))
        routing, _, choice = decode(sample, qubo, cands)
        best = (routing, energy, choice)
    return {'routing': best[0], 'energy': best[1], 'choice': best[2],
            'time_s': elapsed, 'feasible_fraction': n_feas / n_all,
            'used_repair': used_repair}

