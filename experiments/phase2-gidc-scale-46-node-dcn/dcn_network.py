# dcn_network.py   (Architecture layers 1-2: data sources and network modelling)
# -----------------------------------------------------------------------------
# Builds the DCN graph and generates synthetic traffic demand matrices.
# Two topologies are provided:
#   build_nepal_dcn()  : the 46-node GIDC-scale model from topology_config.py
#   build_fat_tree(k)  : the standard k-ary fat-tree, used for scaling studies
# Both return a NetworkX graph with the same attributes, so every downstream
# module is topology-agnostic. When field data arrives, only a new builder that
# reads the surveyed topology needs to be written.
#
# Edge attributes : capacity (Gbps), latency (ms), link_type, cost
# Node attribute  : layer in {core, aggregation, edge, server}
# -----------------------------------------------------------------------------

import random
import numpy as np
import networkx as nx
import matplotlib
import matplotlib.pyplot as plt

from topology_config import (CORE_NODES, AGG_NODES, EDGE_NODES, SERVER_NODES,
                             LINKS, RACK_WEIGHTS, NIC_GBPS, TRAFFIC_SCENARIOS)


def _add_link(G, u, v, cap, lat, ltype):
    # 'cost' ranks paths by hop count first and by latency second
    G.add_edge(u, v, capacity=cap, latency=lat, link_type=ltype,
               cost=1.0 + 0.01 * lat)


def build_nepal_dcn():
    G = nx.Graph()
    for layer, nodes in (('core', CORE_NODES), ('aggregation', AGG_NODES),
                         ('edge', EDGE_NODES), ('server', SERVER_NODES)):
        for n in nodes:
            G.add_node(n, layer=layer)
    for (u, v, cap, lat, ltype) in LINKS:
        _add_link(G, u, v, cap, lat, ltype)
    return G

def build_fat_tree(k, cap=1.0, lat=0.5):
    """Standard k-ary fat-tree: k pods, (k/2)^2 cores, (k/2) servers per edge."""
    assert k % 2 == 0 and k >= 4
    h = k // 2
    G = nx.Graph()
    cores = [f'C{i}' for i in range(h * h)]
    for c in cores:
        G.add_node(c, layer='core')
    for p in range(k):
        aggs = [f'A{p}_{j}' for j in range(h)]
        edges = [f'E{p}_{j}' for j in range(h)]
        for a in aggs:
            G.add_node(a, layer='aggregation')
        for e in edges:
            G.add_node(e, layer='edge')
        for j, a in enumerate(aggs):
            for e in edges:
                _add_link(G, a, e, cap, lat, 'agg-edge')
            for c in cores[j * h:(j + 1) * h]:
                _add_link(G, c, a, cap, lat, 'core-agg')
        for j, e in enumerate(edges):
            for s in range(h):
                sv = f'S{p}_{j}_{s}'
                G.add_node(sv, layer='server')
                _add_link(G, e, sv, cap, 0.1, 'edge-server')
    return G

def servers_of(G):
    return [n for n, d in G.nodes(data=True) if d['layer'] == 'server']


def fabric_links(G):
    """All directed fabric links (server access links excluded)."""
    out = []
    for u, v, d in G.edges(data=True):
        if d['link_type'] != 'edge-server':
            out.append((u, v))
            out.append((v, u))
    return out


def print_topology_summary(G):
    print('=' * 66)
    print('DCN TOPOLOGY SUMMARY')
    print('=' * 66)
    for layer in ('core', 'aggregation', 'edge', 'server'):
        nodes = [n for n, d in G.nodes(data=True) if d['layer'] == layer]
        print(f'  {layer:12s}: {len(nodes):3d} nodes')
    print(f'  Total nodes : {G.number_of_nodes()}')
    print(f'  Total links : {G.number_of_edges()}  '
          f'(fabric directed links: {len(fabric_links(G))})')
    counts = {}
    for u, v, d in G.edges(data=True):
        key = (d['link_type'], d['capacity'])
        counts[key] = counts.get(key, 0) + 1
    for (lt, cap), n in sorted(counts.items()):
        print(f'    {lt:12s}: {n:3d} links at {cap:g} Gbps')

def generate_traffic_matrix(G, scenario='business_hours', seed=42,
                            n_flows=None, demand_scale=1.0,
                            rack_weights=None, verbose=True):
    """
    Generate a synthetic flow set (server-to-server demands, in Gbps).

    Endpoint selection is gravity-style: P(src, dst) is proportional to
    w(src) * w(dst), where w is the traffic weight of the server's rack. This
    reproduces the uneven rack popularity seen in measured DCN traces. Flow
    sizes are drawn per class (elephant / background / burst). Per-server
    egress and ingress are capped at the NIC rate so the demand set is
    physically feasible. Servers in the same rack are avoided for elephant and
    background flows, because intra-rack traffic never touches the fabric.
    """
    cfg = TRAFFIC_SCENARIOS[scenario]
    rng = random.Random(seed)
    servers = servers_of(G)
    rack_of = {s: next(iter(G.neighbors(s))) for s in servers}
    if rack_weights is None:
        rack_weights = RACK_WEIGHTS
    w = [rack_weights.get(rack_of[s], 1.0) for s in servers]

    n_total = n_flows if n_flows is not None else cfg['n_flows']
    n_el = max(1, round(n_total * cfg['mix']['elephant']))
    n_bg = max(1, round(n_total * cfg['mix']['background']))
    n_bu = max(0, n_total - n_el - n_bg)
    plan = ['elephant'] * n_el + ['background'] * n_bg + ['burst'] * n_bu

    egress = {s: 0.0 for s in servers}
    ingress = {s: 0.0 for s in servers}
    flows = []
    for ftype in plan:
        lo, hi = cfg['demand'][ftype]
        for _ in range(300):
            src, dst = rng.choices(servers, weights=w, k=2)
            if src == dst:
                continue
            if ftype != 'burst' and rack_of[src] == rack_of[dst]:
                continue
            d = round(rng.uniform(lo, hi) * demand_scale, 3)
            if egress[src] + d <= NIC_GBPS and ingress[dst] + d <= NIC_GBPS:
                egress[src] += d
                ingress[dst] += d
                flows.append({'src': src, 'dst': dst, 'demand': d,
                              'flow_type': ftype})
                break
    rng.shuffle(flows)
    for i, f in enumerate(flows):
        f['id'] = i

    if verbose:
        total = sum(f['demand'] for f in flows)
        print(f"Traffic scenario '{scenario}': {len(flows)} flows, "
              f'total demand {total:.2f} Gbps')
        for t in ('elephant', 'background', 'burst'):
            sel = [f['demand'] for f in flows if f['flow_type'] == t]
            if sel:
                print(f'    {t:10s}: {len(sel):3d} flows, '
                      f'mean {np.mean(sel):.3f} Gbps')
    return flows

