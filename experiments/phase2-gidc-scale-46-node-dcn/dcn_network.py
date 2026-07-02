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

def print_flow_sample(flows, n=8):
    print(f"\n  {'ID':>3} {'Src':>6} {'Dst':>6} {'Demand(G)':>10}  Class")
    for f in flows[:n]:
        print(f"  {f['id']:>3} {f['src']:>6} {f['dst']:>6} "
              f"{f['demand']:>10.3f}  {f['flow_type']}")
    if len(flows) > n:
        print(f'  ... {len(flows) - n} more flows')


def visualize_topology(G, path='nepal_dcn_topology.png'):
    """Monochrome layered drawing of the GIDC-scale model."""
    pos = {}
    for i, n in enumerate(CORE_NODES):
        pos[n] = (6.7 + (i - 0.5) * 3.0, 8.0)
    for i, n in enumerate(AGG_NODES):
        pod, j = divmod(i, 2)
        pos[n] = (pod * 6.8 + 3.3 + (j - 0.5) * 2.4, 5.6)
    for i, n in enumerate(EDGE_NODES):
        pos[n] = (i * 1.7 + 1.07, 3.2)
    for i, n in enumerate(SERVER_NODES):
        r, s = divmod(i, 4)
        pos[n] = (r * 1.7 + s * 0.38 + 0.5, 1.0)

    style = {'core': ('#1a1a1a', 1300, 's'), 'aggregation': ('#555555', 900, 's'),
             'edge': ('#8c8c8c', 600, 's'), 'server': ('#d0d0d0', 150, 'o')}
    ewidth = {'backbone': 3.0, 'core-agg': 1.8, 'agg-edge': 1.0, 'edge-server': 0.5}

    fig, ax = plt.subplots(figsize=(16, 9))
    for lt, wd in ewidth.items():
        el = [(u, v) for u, v, d in G.edges(data=True) if d['link_type'] == lt]
        nx.draw_networkx_edges(G, pos, edgelist=el, width=wd,
                               edge_color='#444444', ax=ax)
    for layer, (col, size, shp) in style.items():
        nl = [n for n, d in G.nodes(data=True) if d['layer'] == layer]
        nx.draw_networkx_nodes(G, pos, nodelist=nl, node_color=col,
                               node_size=size, node_shape=shp,
                               edgecolors='black', ax=ax)
    labels = {n: n for n in CORE_NODES + AGG_NODES + EDGE_NODES}
    nx.draw_networkx_labels(G, pos, labels=labels, font_size=8,
                            font_color='white', font_weight='bold', ax=ax)
    for text, y in (('Core (10 Gbps)', 8.6), ('Aggregation (10 / 1 Gbps)', 6.2),
                    ('Edge / ToR (1 Gbps)', 3.8), ('Servers (1 Gbps NIC)', 1.5)):
        ax.text(-0.2, y, text, fontsize=9, style='italic')
    ax.set_title('GIDC-Scale DCN Model: 2 Core, 4 Aggregation, 8 Edge, '
                 '32 Servers (assumed parameters)', fontsize=12)
    ax.axis('off')
    plt.tight_layout()
    plt.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f'Topology diagram saved to {path}')


if __name__ == '__main__':
    G = build_nepal_dcn()
    print_topology_summary(G)
    flows = generate_traffic_matrix(G, 'business_hours')
    print_flow_sample(flows)
    visualize_topology(G)
