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


def solve_gurobi(G, flows, cands, time_limit=60.0):
    try:
        import gurobipy as gp
        from gurobipy import GRB
    except ImportError:
        return None
    try:
        m = gp.Model('dcn_routing')
        m.Params.OutputFlag = 0
        m.Params.TimeLimit = time_limit
        x = {(f['id'], p): m.addVar(vtype=GRB.BINARY)
             for f in flows for p in range(len(cands[f['id']]))}
        for f in flows:
            m.addConstr(gp.quicksum(x[f['id'], p]
                                    for p in range(len(cands[f['id']]))) == 1)
        link_expr = defaultdict(gp.LinExpr)
        for f in flows:
            for p, path in enumerate(cands[f['id']]):
                for l in path['fabric_links']:
                    link_expr[l] += f['demand'] * x[f['id'], p]
        u = {}
        for l, expr in link_expr.items():
            u[l] = m.addVar(lb=0.0)
            m.addConstr(u[l] * G[l[0]][l[1]]['capacity'] == expr)
        m.setObjective(gp.quicksum(v * v for v in u.values()), GRB.MINIMIZE)
        t0 = time.perf_counter()
        m.optimize()
        elapsed = time.perf_counter() - t0
        if m.SolCount == 0:
            return None
        choice = {f['id']: next(p for p in range(len(cands[f['id']]))
                                if x[f['id'], p].X > 0.5) for f in flows}
        return {'routing': {fid: cands[fid][p] for fid, p in choice.items()},
                'choice': choice, 'objective': m.ObjVal, 'time_s': elapsed,
                'mip_gap': m.MIPGap, 'optimal': m.Status == GRB.OPTIMAL}
    except Exception as exc:                     # licence limits, etc.
        print(f'  [Gurobi unavailable: {exc}]')
        return None


def estimate_embedding(qubo, timeout=60):
    """Physical qubits needed to embed the QUBO interaction graph on Pegasus P16
    (offline, no QPU token). Requires dwave-ocean-sdk (minorminer, dwave_networkx)."""
    import dwave_networkx as dnx
    import minorminer
    import networkx as nx
    src = nx.Graph()
    src.add_nodes_from(range(qubo['n']))
    iu, ju = np.nonzero(np.triu(qubo['Q'], 1))
    src.add_edges_from(zip(iu.tolist(), ju.tolist()))
    target = dnx.pegasus_graph(16)
    t0 = time.perf_counter()
    emb = minorminer.find_embedding(src.edges(), target.edges(), timeout=timeout,
                                    random_seed=1)
    elapsed = time.perf_counter() - t0
    if not emb:
        return {'success': False, 'logical': qubo['n'], 'time_s': elapsed}
    chains = [len(c) for c in emb.values()]
    return {'success': True, 'logical': qubo['n'], 'physical': int(sum(chains)),
            'max_chain': int(max(chains)), 'mean_chain': float(np.mean(chains)),
            'time_s': elapsed}


def solve_qpu(qubo, cands, num_reads=200, chain_strength=None):
    """Requires a configured D-Wave Leap API token (dwave config create)."""
    from dwave.system import DWaveSampler, EmbeddingComposite
    sampler = EmbeddingComposite(DWaveSampler())
    t0 = time.perf_counter()
    ss = sampler.sample_qubo(qubo['Q_dict'], num_reads=num_reads,
                             chain_strength=chain_strength)
    elapsed = time.perf_counter() - t0
    for sample, energy, occ in ss.data(['sample', 'energy', 'num_occurrences']):
        routing, feas, choice = decode(sample, qubo, cands)
        if feas:
            return {'routing': routing, 'choice': choice, 'energy': energy,
                    'time_s': elapsed, 'qpu_access_us':
                    ss.info.get('timing', {}).get('qpu_access_time')}
    return None

