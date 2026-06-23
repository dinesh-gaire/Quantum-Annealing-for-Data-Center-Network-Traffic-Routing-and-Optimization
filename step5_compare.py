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


def solve_ecmp(G, flows, candidate_paths):
    """
    ECMP (Equal-Cost Multi-Path): distribute flows across
    equal-cost paths in round-robin fashion.
    
    For our topology, if multiple shortest paths exist,
    ECMP distributes flows across them.
    
    We simulate this by assigning flows to paths in round-robin
    order among the shortest (equal-latency) paths.
    """
    
    routing = {}
    
    for flow in flows:
        fid    = flow['id']
        paths  = candidate_paths[fid]
        
        if not paths:
            routing[fid] = None
            continue
        
        # Find minimum latency
        min_latency = min(p['metrics']['total_latency'] for p in paths)
        
        # All paths with minimum latency (equal-cost paths)
        equal_cost = [p for p in paths
                      if p['metrics']['total_latency'] == min_latency]
        
        # Round-robin: assign this flow to one of the equal-cost paths
        # Use flow_id % num_equal_cost as a simple deterministic choice
        chosen = equal_cost[fid % len(equal_cost)]
        
        routing[fid] = {
            'path_idx':  0,
            'path_info': chosen,
        }
    
    return routing


def compare_solutions(methods_results):
    """
    Print a side-by-side comparison table of all methods.
    Also generate a bar chart.
    """
    
    print("\n" + "=" * 70)
    print("COMPARISON: QA vs OSPF vs ECMP")
    print("=" * 70)
    
    # Header
    print(f"\n{'Metric':<30}", end="")
    for method_name, _ in methods_results:
        print(f"{method_name:>15}", end="")
    print()
    print("-" * (30 + 15 * len(methods_results)))
    
    # Max utilization row
    print(f"{'Max Link Utilization (%)':<30}", end="")
    for _, metrics in methods_results:
        val = metrics['max_utilization'] * 100
        print(f"{val:>15.1f}", end="")
    print()
    
    # Avg latency row
    print(f"{'Avg Weighted Latency (ms)':<30}", end="")
    for _, metrics in methods_results:
        val = metrics['avg_latency_ms']
        print(f"{val:>15.2f}", end="")
    print()
    
    # Congestion score row
    print(f"{'Congestion Score':<30}", end="")
    for _, metrics in methods_results:
        val = metrics['congestion_score']
        print(f"{val:>15.4f}", end="")
    print()
    
    print()


def plot_comparison(G, flows, methods_results, candidate_paths):
    """
    Generate two comparison plots:
    1. Bar chart: max utilization and avg latency per method
    2. Link utilization heatmap for each method
    """
    
    method_names = [name for name, _ in methods_results]
    n_methods    = len(methods_results)
    
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    fig.suptitle('Routing Method Comparison: QA vs Classical',
                 fontsize=14, fontweight='bold')
    
    colors = ['#e74c3c', '#3498db', '#2ecc71']
    
    # ── Plot 1: Max Link Utilization ──────────────────────────────────────
    ax1   = axes[0]
    utils = [m['max_utilization'] * 100 for _, m in methods_results]
    bars  = ax1.bar(method_names, utils, color=colors, width=0.5,
                    edgecolor='black', linewidth=0.8)
    
    ax1.set_ylabel('Max Link Utilization (%)', fontsize=11)
    ax1.set_title('Maximum Link Utilization\n(lower = better)',
                  fontsize=11)
    ax1.set_ylim(0, max(utils) * 1.3)
    ax1.axhline(y=100, color='red', linestyle='--',
                linewidth=1, label='100% (congestion)')
    
    for bar, val in zip(bars, utils):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                 f'{val:.1f}%', ha='center', va='bottom', fontweight='bold')
    
    # ── Plot 2: Average Latency ───────────────────────────────────────────
    ax2      = axes[1]
    latencies = [m['avg_latency_ms'] for _, m in methods_results]
    bars2    = ax2.bar(method_names, latencies, color=colors, width=0.5,
                       edgecolor='black', linewidth=0.8)
    
    ax2.set_ylabel('Avg Weighted Latency (ms)', fontsize=11)
    ax2.set_title('Average Weighted Path Latency\n(lower = better)',
                  fontsize=11)
    ax2.set_ylim(0, max(latencies) * 1.3)
    
    for bar, val in zip(bars2, latencies):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
                 f'{val:.2f}ms', ha='center', va='bottom',
                 fontweight='bold')
    
    # ── Plot 3: Congestion Score ──────────────────────────────────────────
    ax3     = axes[2]
    scores  = [m['congestion_score'] for _, m in methods_results]
    bars3   = ax3.bar(method_names, scores, color=colors, width=0.5,
                      edgecolor='black', linewidth=0.8)
    
    ax3.set_ylabel('Congestion Score (sum of util²)', fontsize=11)
    ax3.set_title('Congestion Score\n(lower = better, matches QUBO objective)',
                  fontsize=11)
    ax3.set_ylim(0, max(scores) * 1.3)
    
    for bar, val in zip(bars3, scores):
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.005,
                 f'{val:.3f}', ha='center', va='bottom', fontweight='bold')
    
    plt.tight_layout()
    plt.savefig('comparison.png', dpi=150, bbox_inches='tight')
    plt.show()
    print("Comparison chart saved to comparison.png")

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
    
    # ── Method 3: ECMP ────────────────────────────────────────────────────
    print("\n[3/3] Solving with ECMP (Equal-Cost Multi-Path)...")
    routing_ecmp = solve_ecmp(G, flows, candidate_paths)
    metrics_ecmp = compute_network_metrics(G, flows, routing_ecmp,
                                            candidate_paths)
    print_solution(routing_ecmp, metrics_ecmp, flows, candidate_paths,
                   label="ECMP — Equal-Cost Multi-Path")
    
    # ── Comparison Table ──────────────────────────────────────────────────
    methods_results = [
        ("QA/SA",  metrics_qa),
        ("OSPF",   metrics_ospf),
        ("ECMP",   metrics_ecmp),
    ]
    compare_solutions(methods_results)
    
    # ── Bar Chart ─────────────────────────────────────────────────────────
    plot_comparison(G, flows, methods_results, candidate_paths)
    
    # ── Final verdict ─────────────────────────────────────────────────────
    print("=" * 60)
    print("FINAL VERDICT")
    print("=" * 60)
    
    best_method = min(methods_results,
                      key=lambda x: x[1]['congestion_score'])
    print(f"\nLowest congestion score: {best_method[0]}")
    print(f"  Score = {best_method[1]['congestion_score']:.4f}")
    
    best_latency = min(methods_results,
                       key=lambda x: x[1]['avg_latency_ms'])
    print(f"\nLowest average latency: {best_latency[0]}")
    print(f"  Latency = {best_latency[1]['avg_latency_ms']:.2f} ms")
    
    print(f"\nQA feasible solution found: {feasible_qa}")
    print(f"QA energy: {best_energy:.4f}")