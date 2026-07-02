# dcn_paths.py   (Architecture layer 2: candidate path generation)
# -----------------------------------------------------------------------------
# A path is stored as a dict:
#   nodes        : list of node names from source server to destination server
#   fabric_links : directed (u, v) links of the fabric used by the path.
#                  Server access links are excluded, because every path of a
#                  flow uses the same access link, so they cannot be influenced
#                  by routing and would only add a constant to the objective.
#   latency, hops
# -----------------------------------------------------------------------------

import itertools
import networkx as nx


def make_path(G, nodes):
    fabric, lat = [], 0.0
    for u, v in zip(nodes[:-1], nodes[1:]):
        d = G[u][v]
        lat += d['latency']
        if d['link_type'] != 'edge-server':
            fabric.append((u, v))
    return {'nodes': list(nodes), 'fabric_links': fabric,
            'latency': lat, 'hops': len(nodes) - 1}


def equal_cost_paths(G, src, dst):
    """All minimum-hop paths (the ECMP set), in deterministic order."""
    return sorted(nx.all_shortest_paths(G, src, dst))

def _spread(items, k):
    """Pick k items evenly spread over a sorted list (keeps path diversity)."""
    n = len(items)
    if n <= k:
        return list(items)
    idx = sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})
    return [items[i] for i in idx]


def candidate_paths_for_pair(G, src, dst, k):
    """
    Up to k candidate paths. Minimum-hop paths are chosen first, spread evenly
    so that they differ in the aggregation AND core switch used (choosing the
    k lowest-latency ones would put every candidate on the same uplink and
    remove the routing choice). If fewer than k minimum-hop paths exist,
    the set is completed with the next-shortest detours.
    """
    base = equal_cost_paths(G, src, dst)
    chosen = _spread(base, k)
    if len(chosen) < k:
        have = {tuple(p) for p in chosen}
        for p in itertools.islice(nx.shortest_simple_paths(G, src, dst,
                                                           weight='cost'), 3 * k):
            if tuple(p) not in have:
                chosen.append(p)
                have.add(tuple(p))
            if len(chosen) == k:
                break
    return [make_path(G, p) for p in chosen]


def generate_candidate_paths(G, flows, k=4):
    cache, cands = {}, {}
    for f in flows:
        key = (f['src'], f['dst'])
        if key not in cache:
            cache[key] = candidate_paths_for_pair(G, f['src'], f['dst'], k)
        cands[f['id']] = cache[key]
    return cands
