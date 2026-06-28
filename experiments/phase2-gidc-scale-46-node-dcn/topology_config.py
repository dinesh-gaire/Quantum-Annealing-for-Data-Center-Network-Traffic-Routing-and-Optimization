# topology_config.py
# -----------------------------------------------------------------------------
# Configuration of the GIDC-scale DCN model and its synthetic traffic scenarios.
#
# IMPORTANT - STATUS OF THESE NUMBERS
# Everything in this file is an ASSUMED MODEL, not measured data. It follows
# the general structure of a small three-tier government data center
# (core / aggregation / top-of-rack / servers), at a scale consistent with a
# Tier-III facility. Link capacities, rack weights and demand ranges are
# placeholders. They are to be REPLACED by values obtained from the field
# survey (GIDC/NITC, Nepal Telecom NOC) in Phase 2 of the project.
#
# The model must therefore be described as "a synthetic, GIDC-scale topology
# used to exercise the pipeline", never as the documented GIDC architecture.
#
# Topology (46 nodes):
#   2 core routers  +  4 aggregation switches (2 pods x 2)
#   8 edge / top-of-rack switches (4 per pod)  +  32 servers (4 per rack)
#   Every edge switch has an uplink to both aggregation switches of its pod
#   (2 uplinks per rack); every aggregation switch has an uplink to both cores.
# -----------------------------------------------------------------------------

CORE_NODES   = ['CR1', 'CR2']
AGG_NODES    = ['AG1', 'AG2', 'AG3', 'AG4']
EDGE_NODES   = ['ER1', 'ER2', 'ER3', 'ER4', 'ER5', 'ER6', 'ER7', 'ER8']
SERVER_NODES = [f'SV{r}{s}' for r in range(1, 9) for s in range(1, 5)]

# Pod structure: aggregation switches serving each group of edge switches
PODS = {
    'pod1': {'agg': ['AG1', 'AG2'], 'edge': ['ER1', 'ER2', 'ER3', 'ER4']},
    'pod2': {'agg': ['AG3', 'AG4'], 'edge': ['ER5', 'ER6', 'ER7', 'ER8']},
}

# Capacities in Gbps, latencies in ms (ASSUMED)
CAP = {'backbone': 10.0, 'core-agg': 10.0, 'agg-edge': 1.0, 'edge-server': 1.0}
LAT = {'backbone': 0.5,  'core-agg': 1.0,  'agg-edge': 0.5, 'edge-server': 0.1}


def build_link_list():
    """Return the list of (u, v, capacity, latency, link_type) tuples."""
    links = [('CR1', 'CR2', CAP['backbone'], LAT['backbone'], 'backbone')]
    for c in CORE_NODES:
        for a in AGG_NODES:
            links.append((c, a, CAP['core-agg'], LAT['core-agg'], 'core-agg'))
    for pod in PODS.values():
        for a in pod['agg']:
            for e in pod['edge']:
                links.append((a, e, CAP['agg-edge'], LAT['agg-edge'], 'agg-edge'))
    for r, e in enumerate(EDGE_NODES, start=1):
        for s in range(1, 5):
            links.append((e, f'SV{r}{s}', CAP['edge-server'],
                          LAT['edge-server'], 'edge-server'))
    return links


LINKS = build_link_list()

# Relative traffic weight of each rack (ASSUMED). A weight of 3 means servers in
# that rack send and receive about three times more than a rack of weight 1.
# This produces the uneven, hot-spot structure seen in real DCN traces. The
# actual weights are to be estimated from NetFlow/SNMP data in the field study.
RACK_WEIGHTS = {
    'ER1': 3.0, 'ER2': 2.0, 'ER3': 2.0, 'ER4': 1.0,
    'ER5': 1.5, 'ER6': 1.0, 'ER7': 1.0, 'ER8': 1.5,
}

# NIC capacity of every server in Gbps; per-server offered load never exceeds it
NIC_GBPS = 1.0