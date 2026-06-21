# step5_compare.py
# Step 7: OSPF (Dijkstra) baseline + full comparison

import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

from step1_network import build_dcn_topology, define_flows
from step2_paths    import (generate_all_candidate_paths,
                             build_link_path_index,
                             compute_path_metrics)
from step3_qubo     import build_qubo, build_variable_index
from step4_solveqa import (solve_with_sa, decode_solution,
                              compute_network_metrics, print_solution)


def solve_ospf(G, flows):
    """
    OSPF equivalent: for each flow, use Dijkstra's shortest path
    based on latency — no awareness of other flows, no load balancing.
    
    This is exactly what OSPF does: each flow independently
    chooses the minimum-latency path, ignoring congestion.
    
    Returns a routing dict in the same format as decode_solution().
    """
    
    routing = {}
    
    for flow in flows:
        fid = flow['id']
        src = flow['src']
        dst = flow['dst']
        
        # Dijkstra's shortest path by latency
        try:
            path_nodes = nx.dijkstra_path(G, src, dst, weight='latency')
            metrics    = compute_path_metrics(G, path_nodes)
            
            routing[fid] = {
                'path_idx':  0,  # dummy — OSPF picks one path
                'path_info': {
                    'nodes':   path_nodes,
                    'metrics': metrics,
                },
            }
        except nx.NetworkXNoPath:
            routing[fid] = None
    
    return routing


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    
    # ── Setup ─────────────────────────────────────────────────────────────
    G               = build_dcn_topology()
    flows           = define_flows()
    candidate_paths = generate_all_candidate_paths(G, flows, k=3)
    link_index      = build_link_path_index(candidate_paths)
    
    Q, Q_dict, var_index, var_list, lam = build_qubo(
        G, flows, candidate_paths, link_index
    )
    
    # ── Method 1: QA (Simulated Annealing) ────────────────────────────────
    print("\n[1/3] Solving with QA — Simulated Annealing (neal)...")
    best_sample, best_energy, sampleset = solve_with_sa(Q_dict,
                                                         num_reads=2000)
    routing_qa, feasible_qa = decode_solution(best_sample, var_list,
                                               candidate_paths, flows)
    metrics_qa = compute_network_metrics(G, flows, routing_qa,
                                          candidate_paths)
    
    print_solution(routing_qa, metrics_qa, flows, candidate_paths,
                   label="QA — Simulated Annealing")
    
    # ── Method 2: OSPF (Dijkstra) ─────────────────────────────────────────
    print("\n[2/3] Solving with OSPF (Dijkstra shortest path)...")
    routing_ospf = solve_ospf(G, flows)
    metrics_ospf = compute_network_metrics(G, flows, routing_ospf,
                                            candidate_paths)
    print_solution(routing_ospf, metrics_ospf, flows, candidate_paths,
                   label="OSPF — Dijkstra Shortest Path")
    
    