# step6_mininet.py
# Mininet integration — fixed version
# Run with: sudo /path/to/conda/python step6_mininet.py

import sys
import time
import json
import re

# Import your existing modules first
sys.path.insert(0, '/home/dineshgaire/Desktop/Major Project/quantum_dcn_prototype')

from step1_network  import build_dcn_topology, define_flows
from step2_paths    import generate_all_candidate_paths, build_link_path_index
from step3_qubo     import build_qubo
from step4_solve_qa import solve_with_sa, decode_solution
from step5_compare  import solve_ospf

# Add Mininet path AFTER scientific/project imports
sys.path.append('/usr/lib/python3/dist-packages')

from mininet.net        import Mininet
from mininet.node       import OVSSwitch, RemoteController
from mininet.link       import TCLink
from mininet.log        import setLogLevel
from mininet.util       import dumpNodeConnections
from mininet.clean import cleanup
cleanup()




# ─── Build Mininet topology ──────────────────────────────────────────────────

def create_network():
    """
    Create the 6-switch + 2-host Mininet network.
    Bandwidth capped at 1000 Mbps (Mininet limit).
    Returns the net object (not started yet).
    """

    net = Mininet(
        switch=OVSSwitch,
        controller=RemoteController,
        link=TCLink,
        autoSetMacs=True,
        autoStaticArp=True   # pre-populate ARP tables — avoids ARP delays in experiments
    )

    # Controller
    c0 = net.addController(
        'c0',
        controller=RemoteController,
        ip='127.0.0.1',
        port=6653
    )

    # Switches
    C1 = net.addSwitch('C1', dpid='0000000000000001')
    C2 = net.addSwitch('C2', dpid='0000000000000002')
    A1 = net.addSwitch('A1', dpid='0000000000000003')
    A2 = net.addSwitch('A2', dpid='0000000000000004')
    E1 = net.addSwitch('E1', dpid='0000000000000005')
    E2 = net.addSwitch('E2', dpid='0000000000000006')

    # Hosts
    h1 = net.addHost('h1', ip='10.0.0.1/24', mac='00:00:00:00:00:01')
    h2 = net.addHost('h2', ip='10.0.0.2/24', mac='00:00:00:00:00:02')

    # Links — all bandwidth capped at 1000 Mbps (Mininet's max)
    # Core-core backbone
    net.addLink(C1, C2, bw=1000, delay='0.5ms', use_htb=True)

    # Core to aggregation
    net.addLink(C1, A1, bw=1000, delay='1ms',   use_htb=True)
    net.addLink(C1, A2, bw=1000, delay='1ms',   use_htb=True)
    net.addLink(C2, A1, bw=1000, delay='1ms',   use_htb=True)
    net.addLink(C2, A2, bw=1000, delay='1ms',   use_htb=True)

    # Aggregation to edge — these are the bottleneck links
    # Using 500 Mbps to create realistic congestion with our traffic demands
    net.addLink(A1, E1, bw=500, delay='0.5ms', use_htb=True)
    net.addLink(A2, E2, bw=500, delay='0.5ms', use_htb=True)
    net.addLink(A1, E2, bw=500, delay='0.8ms', use_htb=True)  # cross-link
    net.addLink(A2, E1, bw=500, delay='0.8ms', use_htb=True)  # cross-link

    # Host to edge
    net.addLink(h1, E1, bw=1000, delay='0.1ms', use_htb=True)
    net.addLink(h2, E2, bw=1000, delay='0.1ms', use_htb=True)

    return net


