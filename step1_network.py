# step1_network.py
# Step 1: Build 6-node DCN topology in NetworkX
# Step 2: Define 4 flows

import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

def build_dcn_topology():
    """
    Build a 6-node fat-tree-like DCN topology.
    
    Nodes:
        C1, C2  = Core switches      (layer 3 - top)
        A1, A2  = Aggregation switches (layer 2 - middle)
        E1, E2  = Edge switches       (layer 1 - bottom)
    
    Links have two attributes:
        capacity : maximum bandwidth in Gbps
        latency  : link propagation delay in ms
    """
    
    G = nx.Graph()  # undirected — traffic can flow both ways
    
    # ── Add nodes with their layer attribute ──────────────────────────────
    G.add_node('C1', layer='core')
    G.add_node('C2', layer='core')
    G.add_node('A1', layer='aggregation')
    G.add_node('A2', layer='aggregation')
    G.add_node('E1', layer='edge')
    G.add_node('E2', layer='edge')
    
    # ── Add links ─────────────────────────────────────────────────────────
    # Format: add_edge(node1, node2, capacity=Gbps, latency=ms)
    #
    # Core-to-core backbone: high capacity
    G.add_edge('C1', 'C2', capacity=10.0, latency=0.5)
    
    # Core-to-aggregation: high capacity
    G.add_edge('C1', 'A1', capacity=10.0, latency=1.0)
    G.add_edge('C1', 'A2', capacity=10.0, latency=1.0)
    G.add_edge('C2', 'A1', capacity=10.0, latency=1.0)
    G.add_edge('C2', 'A2', capacity=10.0, latency=1.0)
    
    # Aggregation-to-edge: lower capacity (bottleneck links)
    # These are the links most likely to get congested
    # Edge-to-aggregation links — increase capacity AND add cross-links
    G.add_edge('A1', 'E1', capacity=3.0, latency=0.5)
    G.add_edge('A2', 'E2', capacity=3.0, latency=0.5)

    #cross-links so flows have real path choices
    G.add_edge('A1', 'E2', capacity=3.0, latency=0.8)  # slightly higher latency
    G.add_edge('A2', 'E1', capacity=3.0, latency=0.8)  # to create path preference
    
    return G


def define_flows():
    """
    Define 4 traffic flows.
    Each flow: (flow_id, source, destination, demand_in_Gbps)
    
    All flows go between edge switches — realistic because
    servers/hosts connect at the edge layer.
    """
    
    flows = [
        {'id': 0, 'src': 'E1', 'dst': 'E2', 'demand': 0.6},
        {'id': 1, 'src': 'E2', 'dst': 'E1', 'demand': 0.5},
        {'id': 2, 'src': 'E1', 'dst': 'E2', 'demand': 0.8},
        {'id': 3, 'src': 'E2', 'dst': 'E1', 'demand': 0.4},
    ]
    
    return flows


def visualize_topology(G):
    """Draw the network topology."""
    
    # Manual positions for clean layered layout
    pos = {
        'C1': (1, 3),
        'C2': (3, 3),
        'A1': (1, 2),
        'A2': (3, 2),
        'E1': (1, 1),
        'E2': (3, 1),
    }
    
    # Color nodes by layer
    color_map = {
        'core':        '#e74c3c',   # red
        'aggregation': '#3498db',   # blue
        'edge':        '#2ecc71',   # green
    }
    node_colors = [color_map[G.nodes[n]['layer']] for n in G.nodes()]
    
    plt.figure(figsize=(8, 6))
    
    # Draw the graph
    nx.draw_networkx_nodes(G, pos, node_color=node_colors,
                           node_size=1500, alpha=0.9)
    nx.draw_networkx_labels(G, pos, font_size=12, font_weight='bold')
    nx.draw_networkx_edges(G, pos, width=2, alpha=0.7)
    
    # Edge labels: show capacity
    edge_labels = {(u, v): f"{d['capacity']}G\n{d['latency']}ms"
                   for u, v, d in G.edges(data=True)}
    nx.draw_networkx_edge_labels(G, pos, edge_labels, font_size=8)
    
    # Legend
    patches = [
        mpatches.Patch(color='#e74c3c', label='Core'),
        mpatches.Patch(color='#3498db', label='Aggregation'),
        mpatches.Patch(color='#2ecc71', label='Edge'),
    ]
    plt.legend(handles=patches, loc='upper right')
    
    plt.title('6-Node DCN Topology\n(capacity in Gbps, latency in ms)',
              fontsize=13)
    plt.axis('off')
    plt.tight_layout()
    plt.savefig('topology.png', dpi=150, bbox_inches='tight')
    plt.show()
    print("Topology saved to topology.png")


if __name__ == '__main__':
    
    G = build_dcn_topology()
    flows = define_flows()
    
    print("=" * 50)
    print("NETWORK TOPOLOGY")
    print("=" * 50)
    print(f"Nodes ({G.number_of_nodes()}): {list(G.nodes())}")
    print(f"\nLinks ({G.number_of_edges()}):")
    for u, v, data in G.edges(data=True):
        print(f"  {u} ↔ {v} | capacity={data['capacity']} Gbps"
              f" | latency={data['latency']} ms")
    
    print("\n" + "=" * 50)
    print("TRAFFIC FLOWS")
    print("=" * 50)
    for f in flows:
        print(f"  Flow {f['id']}: {f['src']} → {f['dst']}"
              f" | demand={f['demand']} Gbps")
    
    visualize_topology(G)