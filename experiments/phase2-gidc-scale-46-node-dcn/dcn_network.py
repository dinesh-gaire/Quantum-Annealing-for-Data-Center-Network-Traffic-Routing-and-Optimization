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