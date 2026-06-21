# step4_solve_qa.py
# Step 5: Solve QUBO using neal (Simulated Annealing)
# Step 6: Decode solution and compute network metrics

import neal
import numpy as np
from step1_network import build_dcn_topology, define_flows
from step2_paths import (generate_all_candidate_paths,
                          build_link_path_index)
from step3_qubo import build_qubo, build_variable_index


def solve_with_sa(Q_dict, num_reads=2000):
    """
    Solve the QUBO using D-Wave's Simulated Annealing (neal).
    
    num_reads: how many independent SA runs to perform.
               More runs = better chance of finding global minimum.
               2000 is good for small problems.
    
    Returns the best sample found (dict: variable_index -> 0 or 1)
    and the full sample set.
    """
    
    sampler   = neal.SimulatedAnnealingSampler()
    sampleset = sampler.sample_qubo(Q_dict, num_reads=num_reads,
                                     num_sweeps=1000)
    
    # .first gives the sample with lowest energy
    best_sample = sampleset.first.sample
    best_energy = sampleset.first.energy
    
    return best_sample, best_energy, sampleset


def decode_solution(best_sample, var_list, candidate_paths, flows):
    """
    Convert the raw binary solution (variable index -> 0/1)
    into a human-readable routing assignment.
    
    Returns:
        routing: dict mapping flow_id -> chosen path dict
        feasible: True if exactly one path chosen per flow
    """
    
    # Group variables by flow
    routing   = {}
    feasible  = True
    
    flow_ids = sorted(candidate_paths.keys())
    
    for fid in flow_ids:
        num_paths      = len(candidate_paths[fid])
        chosen_paths   = []
        
        for p_idx in range(num_paths):
            # Find this variable's index
            for var_idx, (vfid, vpidx) in enumerate(var_list):
                if vfid == fid and vpidx == p_idx:
                    if best_sample.get(var_idx, 0) == 1:
                        chosen_paths.append(p_idx)
                    break
        
        if len(chosen_paths) != 1:
            feasible = False
            routing[fid] = None  # constraint violated
        else:
            routing[fid] = {
                'path_idx':  chosen_paths[0],
                'path_info': candidate_paths[fid][chosen_paths[0]],
            }
    
    return routing, feasible


def compute_network_metrics(G, flows, routing, candidate_paths):
    """
    Given a routing assignment, compute network performance metrics:
    
    1. Link utilization: load / capacity for each link
    2. Max link utilization: the most congested link (bottleneck)
    3. Average latency: demand-weighted average path latency
    4. Congestion score: sum of (utilization)^2 — matches QUBO objective
    
    Returns a dict of metrics.
    """
    
    demand = {f['id']: f['demand'] for f in flows}
    
    # Track load on each link
    link_load = {}  # frozenset{u,v} -> total load in Gbps
    
    # Track latency per flow
    total_weighted_latency = 0.0
    total_demand           = 0.0
    
    for fid, assignment in routing.items():
        if assignment is None:
            continue  # infeasible flow
        
        path_info = assignment['path_info']
        d         = demand[fid]
        latency   = path_info['metrics']['total_latency']
        
        # Weighted latency contribution
        total_weighted_latency += d * latency
        total_demand           += d
        
        # Add load to each link on this path
        for (u, v) in path_info['metrics']['links_used']:
            link = frozenset({u, v})
            link_load[link] = link_load.get(link, 0.0) + d
    
    # Compute utilization for each link
    link_utilization = {}
    congestion_score = 0.0
    
    for link, load in link_load.items():
        u_node, v_node  = tuple(link)
        cap             = G[u_node][v_node]['capacity']
        utilization     = load / cap
        link_utilization[link] = utilization
        congestion_score       += utilization ** 2
    
    max_utilization = max(link_utilization.values()) if link_utilization else 0
    avg_latency     = (total_weighted_latency / total_demand
                       if total_demand > 0 else 0)
    
    return {
        'link_load':        link_load,
        'link_utilization': link_utilization,
        'max_utilization':  max_utilization,
        'avg_latency_ms':   avg_latency,
        'congestion_score': congestion_score,
    }


def print_solution(routing, metrics, flows, candidate_paths,
                   label="QA (Simulated Annealing)"):
    """Pretty-print the routing solution and metrics."""
    
    print(f"\n{'=' * 60}")
    print(f"SOLUTION: {label}")
    print(f"{'=' * 60}")
    
    print("\nRouting Assignment:")
    for fid in sorted(routing.keys()):
        flow   = flows[fid]
        assign = routing[fid]
        if assign is None:
            print(f"  Flow {fid} ({flow['src']}→{flow['dst']}): "
                  f"INFEASIBLE (constraint violated)")
        else:
            path_nodes = assign['path_info']['nodes']
            latency    = assign['path_info']['metrics']['total_latency']
            path_str   = ' → '.join(path_nodes)
            print(f"  Flow {fid} ({flow['src']}→{flow['dst']}, "
                  f"{flow['demand']} Gbps): {path_str} "
                  f"[latency={latency} ms]")
    
    print("\nLink Utilization:")
    for link, util in sorted(metrics['link_utilization'].items(),
                              key=lambda x: -x[1]):
        u, v    = tuple(link)
        load    = metrics['link_load'][link]
        link_str = f"{u} ↔ {v}"
        bar      = "█" * int(util * 20)
        print(f"  {link_str:12s}: {util*100:6.1f}%  {bar}  "
              f"({load:.2f}/{load/util:.1f} Gbps)")
    
    print(f"\nKey Metrics:")
    print(f"  Max link utilization : {metrics['max_utilization']*100:.1f}%")
    print(f"  Avg weighted latency : {metrics['avg_latency_ms']:.2f} ms")
    print(f"  Congestion score     : {metrics['congestion_score']:.4f}")


if __name__ == '__main__':
    
    # Build everything
    G               = build_dcn_topology()
    flows           = define_flows()
    candidate_paths = generate_all_candidate_paths(G, flows, k=3)
    link_index      = build_link_path_index(candidate_paths)
    
    Q, Q_dict, var_index, var_list, lam = build_qubo(
        G, flows, candidate_paths, link_index
    )
    
    # ── Solve with Simulated Annealing ────────────────────────────────────
    print("\nSolving with Simulated Annealing (neal)...")
    best_sample, best_energy, sampleset = solve_with_sa(Q_dict,
                                                         num_reads=2000)
    
    print(f"  Best energy found : {best_energy:.4f}")
    print(f"  Total SA runs     : {len(list(sampleset.samples()))}")
    
    # ── Decode solution ───────────────────────────────────────────────────
    routing, feasible = decode_solution(best_sample, var_list,
                                        candidate_paths, flows)
    print(f"  Solution feasible : {feasible}")
    
    # ── Compute metrics ───────────────────────────────────────────────────
    metrics = compute_network_metrics(G, flows, routing, candidate_paths)
    
    print_solution(routing, metrics, flows, candidate_paths,
                   label="QA — Simulated Annealing (neal)")
    
    # ── Show energy distribution across all SA runs ───────────────────────
    print(f"\nEnergy distribution across {2000} SA runs:")
    energies = [s.energy for s in sampleset.samples()]  # approximate
    # Use record instead
    energies = sampleset.record['energy']
    print(f"  Best  energy: {min(energies):.4f}")
    print(f"  Worst energy: {max(energies):.4f}")
    print(f"  Mean  energy: {np.mean(energies):.4f}")
    print(f"  Runs at best: "
          f"{sum(1 for e in energies if abs(e - min(energies)) < 0.001)}")