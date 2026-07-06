# dcn_baselines.py   (Architecture layer 5: classical routing baselines)
# -----------------------------------------------------------------------------
#   OSPF        : one minimum-hop path per flow, independent of load.
#   ECMP        : hash of the flow identity over ALL equal-cost paths, as in
#                 switch hardware (no knowledge of demand).
#   GFF         : Global First Fit of the Hedera scheduler (Al-Fares et al.,
#                 NSDI 2010): flows in arrival order, first candidate path whose
#                 links can still carry the flow; ECMP hash if none fits.
#   SDN-Greedy  : a centralised, load-aware controller (what a Ryu application
#                 would do): flows by decreasing demand, each placed on the
#                 candidate path that adds least to the congestion score.
# All return {flow_id: path dict}, the same format the QUBO decoder produces.
# -----------------------------------------------------------------------------

import zlib
from collections import defaultdict
from dcn_paths import equal_cost_paths, make_path


def _hash_index(f, n):
    key = f"{f['src']}|{f['dst']}|{f['id']}".encode()
    return zlib.crc32(key) % n


def route_ospf(G, flows):
    routing = {}
    for f in flows:
        routing[f['id']] = make_path(G, equal_cost_paths(G, f['src'], f['dst'])[0])
    return routing


def route_ecmp(G, flows):
    routing = {}
    for f in flows:
        paths = equal_cost_paths(G, f['src'], f['dst'])
        routing[f['id']] = make_path(G, paths[_hash_index(f, len(paths))])
    return routing


def route_gff(G, flows, cands):
    reserved = defaultdict(float)
    routing = {}
    for f in sorted(flows, key=lambda x: x['id']):
        placed = None
        for p in cands[f['id']]:
            if all(reserved[l] + f['demand'] <= G[l[0]][l[1]]['capacity'] + 1e-9
                   for l in p['fabric_links']):
                placed = p
                break
        if placed is None:                      # no fit: fall back to ECMP hash
            paths = equal_cost_paths(G, f['src'], f['dst'])
            placed = make_path(G, paths[_hash_index(f, len(paths))])
        for l in placed['fabric_links']:
            reserved[l] += f['demand']
        routing[f['id']] = placed
    return routing


def route_sdn_greedy(G, flows, cands):
    load = defaultdict(float)
    routing = {}
    for f in sorted(flows, key=lambda x: -x['demand']):
        best, best_inc = None, None
        for p in cands[f['id']]:
            inc = 0.0
            for l in p['fabric_links']:
                c = G[l[0]][l[1]]['capacity']
                inc += ((load[l] + f['demand']) / c) ** 2 - (load[l] / c) ** 2
            if best_inc is None or inc < best_inc - 1e-12:
                best, best_inc = p, inc
        for l in best['fabric_links']:
            load[l] += f['demand']
        routing[f['id']] = best
    return routing
