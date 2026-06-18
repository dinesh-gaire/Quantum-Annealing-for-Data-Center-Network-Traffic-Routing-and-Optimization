# step2_paths.py
# Step 3: Generate k-shortest paths for each flow

import networkx as nx
from step1_network import build_dcn_topology, define_flows


def get_k_shortest_paths(G, source, target, k=3, weight='latency'):
    """
    Find the k shortest paths between source and target.
    'shortest' is measured by total latency (sum of link latencies).
    
    Uses NetworkX's shortest_simple_paths — this yields paths
    in order of increasing total weight.
    
    Returns a list of paths. Each path is a list of node names.
    Example: ['E1', 'A1', 'C1', 'A2', 'E2']
    """
    
    paths = []
    
    # shortest_simple_paths yields paths one by one, in order
    # We take the first k
    try:
        path_generator = nx.shortest_simple_paths(G, source, target,
                                                   weight=weight)
        for i, path in enumerate(path_generator):
            if i >= k:
                break
            paths.append(path)
    except nx.NetworkXNoPath:
        print(f"  WARNING: No path found from {source} to {target}")
    
    return paths


def compute_path_metrics(G, path):
    """
    Given a path (list of nodes), compute:
        total_latency : sum of link latencies along the path (ms)
        links_used    : list of (u,v) tuples — which links are on this path
        bottleneck_capacity : minimum capacity link on this path (Gbps)
    """
    
    total_latency = 0.0
    links_used = []
    min_capacity = float('inf')
    
    for i in range(len(path) - 1):
        u = path[i]
        v = path[i + 1]
        
        link_data = G[u][v]
        total_latency  += link_data['latency']
        min_capacity    = min(min_capacity, link_data['capacity'])
        links_used.append((u, v))
    
    return {
        'total_latency':        total_latency,
        'bottleneck_capacity':  min_capacity,
        'links_used':           links_used,
        'num_hops':             len(path) - 1,
    }


def generate_all_candidate_paths(G, flows, k=3):
    """
    For every flow, generate k candidate paths.
    Returns a dictionary:
        candidate_paths[flow_id] = list of path dicts
    
    Each path dict contains:
        'nodes'   : list of node names
        'metrics' : dict from compute_path_metrics()
    """
    
    candidate_paths = {}
    
    for flow in flows:
        fid = flow['id']
        src = flow['src']
        dst = flow['dst']
        
        raw_paths = get_k_shortest_paths(G, src, dst, k=k)
        
        path_list = []
        for path_nodes in raw_paths:
            metrics = compute_path_metrics(G, path_nodes)
            path_list.append({
                'nodes':   path_nodes,
                'metrics': metrics,
            })
        
        candidate_paths[fid] = path_list
    
    return candidate_paths


def print_candidate_paths(candidate_paths, flows):
    """Pretty-print all candidate paths."""
    
    print("=" * 60)
    print("CANDIDATE PATHS FOR EACH FLOW")
    print("=" * 60)
    
    for flow in flows:
        fid   = flow['id']
        src   = flow['src']
        dst   = flow['dst']
        dem   = flow['demand']
        
        print(f"\nFlow {fid}: {src} → {dst} | demand = {dem} Gbps")
        print("-" * 40)
        
        for p_idx, path_info in enumerate(candidate_paths[fid]):
            nodes   = path_info['nodes']
            metrics = path_info['metrics']
            
            path_str  = ' → '.join(nodes)
            latency   = metrics['total_latency']
            bottleneck = metrics['bottleneck_capacity']
            hops      = metrics['num_hops']
            
            print(f"  Path {p_idx}: {path_str}")
            print(f"           latency={latency} ms | "
                  f"bottleneck={bottleneck} Gbps | hops={hops}")


# ── Build a lookup: which paths use a given link? ─────────────────────────────
def build_link_path_index(candidate_paths):
    """
    Build a reverse index: for each link (u,v),
    which (flow_id, path_idx) pairs use it?
    
    This is needed to build the QUBO congestion terms.
    A link is represented as a frozenset {u,v} (undirected).
    """
    
    link_index = {}  # link -> list of (flow_id, path_idx)
    
    for fid, path_list in candidate_paths.items():
        for p_idx, path_info in enumerate(path_list):
            for (u, v) in path_info['metrics']['links_used']:
                link = frozenset({u, v})
                if link not in link_index:
                    link_index[link] = []
                link_index[link].append((fid, p_idx))
    
    return link_index


if __name__ == '__main__':
    
    G     = build_dcn_topology()
    flows = define_flows()
    
    candidate_paths = generate_all_candidate_paths(G, flows, k=3)
    print_candidate_paths(candidate_paths, flows)
    
    link_index = build_link_path_index(candidate_paths)
    
    print("\n" + "=" * 60)
    print("LINK USAGE INDEX")
    print("=" * 60)
    for link, users in link_index.items():
        link_str = ' ↔ '.join(sorted(link))
        print(f"  {link_str}: used by {users}")