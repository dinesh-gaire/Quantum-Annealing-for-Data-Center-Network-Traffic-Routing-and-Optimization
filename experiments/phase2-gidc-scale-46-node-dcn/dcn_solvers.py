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


# -----------------------------------------------------------------------------
# Penalty tuning and classical post-processing
# -----------------------------------------------------------------------------

def solve_sa_tuned(G, flows, cands, tight_lambda, fractions=(0.15, 0.25, 0.4, 0.6, 1.0),
                   num_reads=100, num_sweeps=2000, seed=0):
    """
    Solve the QUBO for several penalty values lambda = fraction * tight_lambda and
    keep the best FEASIBLE routing. The tight bound guarantees feasibility but
    makes the energy landscape too rugged for single-bit-flip annealing (moving
    a flow between paths passes through an infeasible state that costs lambda),
    so smaller values usually give better routings as long as reads stay feasible.
    """
    from dcn_qubo import build_qubo, congestion_direct
    best, total_time = None, 0.0
    for fr in fractions:
        q = build_qubo(G, flows, cands, lambda_value=fr * tight_lambda)
        s = solve_sa(q, cands, num_reads=num_reads, num_sweeps=num_sweeps, seed=seed)
        total_time += s['time_s']
        if s['used_repair']:
            continue                                   # no feasible read: discard
        cong = congestion_direct(G, flows, cands, s['choice'])
        if best is None or cong < best['congestion']:
            best = dict(s, congestion=cong, lambda_used=fr * tight_lambda,
                        lambda_fraction=fr, n=q['n'], density=q['density'])
    if best is None:                                   # extremely unlikely
        q = build_qubo(G, flows, cands, lambda_value=2 * tight_lambda)
        best = solve_sa(q, cands, num_reads=num_reads, num_sweeps=num_sweeps, seed=seed)
        best.update(lambda_used=2 * tight_lambda, lambda_fraction=2.0,
                    n=q['n'], density=q['density'])
    best['time_s'] = total_time                        # includes the tuning cost
    return best


def local_refine(G, flows, cands, choice, max_rounds=30):
    """
    Flow-move local search: repeatedly re-assign one flow to the candidate path
    that most reduces the congestion score. It is the move that single-bit-flip
    annealing cannot make directly, and corresponds to the classical
    post-processing step used by hybrid solvers. Reported separately from the
    raw QUBO result.
    """
    dem = {f['id']: f['demand'] for f in flows}
    load = defaultdict(float)
    for fid, p in choice.items():
        for l in cands[fid][p]['fabric_links']:
            load[l] += dem[fid]
    cap = lambda l: G[l[0]][l[1]]['capacity']
    choice = dict(choice)
    for _ in range(max_rounds):
        improved = False
        for fid in sorted(choice, key=lambda i: -dem[i]):
            old = choice[fid]
            old_links = set(cands[fid][old]['fabric_links'])
            best_p, best_delta = old, 0.0
            for p, path in enumerate(cands[fid]):
                if p == old:
                    continue
                new_links = set(path['fabric_links'])
                delta = 0.0
                for l in old_links - new_links:
                    delta += ((load[l] - dem[fid]) ** 2 - load[l] ** 2) / cap(l) ** 2
                for l in new_links - old_links:
                    delta += ((load[l] + dem[fid]) ** 2 - load[l] ** 2) / cap(l) ** 2
                if delta < best_delta - 1e-12:
                    best_p, best_delta = p, delta
            if best_p != old:
                for l in old_links:
                    load[l] -= dem[fid]
                for l in cands[fid][best_p]['fabric_links']:
                    load[l] += dem[fid]
                choice[fid] = best_p
                improved = True
        if not improved:
            break
    return {fid: cands[fid][p] for fid, p in choice.items()}, choice
