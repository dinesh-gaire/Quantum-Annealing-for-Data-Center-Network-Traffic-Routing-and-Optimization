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