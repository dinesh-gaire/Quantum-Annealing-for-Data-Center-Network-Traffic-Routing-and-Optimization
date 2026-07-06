# dcn_metrics.py   (Architecture layer 7: theoretical metrics)
# -----------------------------------------------------------------------------
# All metrics are computed on directed fabric links, so the two directions of a
# full-duplex link are loaded independently, as in a real switch.
# -----------------------------------------------------------------------------

import numpy as np
from collections import defaultdict
from dcn_network import fabric_links


def compute_metrics(G, flows, routing):
    """routing: {flow_id: path dict}. Returns a dict of scalar metrics."""
    load = defaultdict(float)
    wlat = whops = tot = 0.0
    for f in flows:
        p = routing[f['id']]
        for l in p['fabric_links']:
            load[l] += f['demand']
        wlat += f['demand'] * p['latency']
        whops += f['demand'] * p['hops']
        tot += f['demand']

    links = fabric_links(G)
    util = np.array([load.get(l, 0.0) / G[l[0]][l[1]]['capacity'] for l in links])
    cap = np.array([G[l[0]][l[1]]['capacity'] for l in links])
    loads = np.array([load.get(l, 0.0) for l in links])
    over = np.maximum(loads - cap, 0.0)
    return {
        'max_util': float(util.max()),
        'mean_util': float(util.mean()),
        'util_std': float(util.std()),
        'congestion': float((util ** 2).sum()),
        'n_overloaded': int((util > 1.0 + 1e-9).sum()),
        'overload_gbps': float(over.sum()),
        'overload_share': float(over.sum() / tot) if tot else 0.0,
        'avg_latency_ms': wlat / tot if tot else 0.0,
        'avg_hops': whops / tot if tot else 0.0,
    }
