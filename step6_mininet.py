# step6_mininet.py
# Mininet integration — fixed version
# Run with: sudo /path/to/conda/python step6_mininet.py

import sys
import time
import json
import re

# Import your existing modules first
sys.path.insert(0, '/home/dineshgaire/Desktop/Major Project/quantum_dcn_prototype')

from step1_network import build_dcn_topology, define_flows
from step2_paths    import generate_all_candidate_paths, build_link_path_index
from step3_qubo     import build_qubo
from step4_solveqa import solve_with_sa, decode_solution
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


# ─── Install routing rules ───────────────────────────────────────────────────

def clear_flows(net):
    """Delete all OpenFlow rules from every switch."""
    for sw_name in ['C1', 'C2', 'A1', 'A2', 'E1', 'E2']:
        sw = net.get(sw_name)
        sw.cmd(f'ovs-ofctl del-flows {sw_name}')


def get_out_port(net, sw_name, neighbor_name):
    """
    Find the output port number on switch sw_name
    that connects to neighbor_name.
    """
    sw = net.get(sw_name)
    for intf in sw.intfList():
        if intf.link:
            intf1 = intf.link.intf1
            intf2 = intf.link.intf2
            other_intf = intf2 if intf1.node == sw else intf1
            if other_intf.node.name == neighbor_name:
                return sw.ports[intf]
    return None


def install_routing(net, routing, flows):
    """
    Install OpenFlow rules for the given routing assignment.

    For each flow, walk its path and install a forwarding rule
    at each switch: match (src_ip, dst_ip) → output port.

    Also install reverse ARP rules so ARP packets are flooded.
    """

    # First: enable ARP flooding on all switches
    for sw_name in ['C1', 'C2', 'A1', 'A2', 'E1', 'E2']:
        sw = net.get(sw_name)
        sw.cmd(f'ovs-ofctl add-flow {sw_name} '
               f'priority=100,arp,actions=flood')

    host_ip = {'E1': '10.0.0.1', 'E2': '10.0.0.2'}

    for fid, assignment in routing.items():
        if assignment is None:
            print(f"  WARNING: Flow {fid} has no assignment, skipping.")
            continue

        path_nodes = assignment['path_info']['nodes']
        flow       = flows[fid]
        src_ip     = host_ip[flow['src']]
        dst_ip     = host_ip[flow['dst']]

        print(f"  Installing Flow {fid} ({src_ip}→{dst_ip}): "
              f"{' → '.join(path_nodes)}")

        # Install at each switch hop
        for i in range(len(path_nodes) - 1):
            current = path_nodes[i]
            nxt     = path_nodes[i + 1]

            # Skip if current node is a host (no switch to configure)
            if current.startswith('h'):
                continue

            out_port = get_out_port(net, current, nxt)

            if out_port is None:
                print(f"    WARNING: Cannot find port {current}→{nxt}")
                continue

            sw = net.get(current)
            sw.cmd(
                f'ovs-ofctl add-flow {current} '
                f'priority=200,'
                f'ip,nw_src={src_ip},nw_dst={dst_ip},'
                f'actions=output:{out_port}'
            )

        # Also: install rule at the destination edge switch
        # to deliver to the host
        last_sw = path_nodes[-1]   # e.g. E2
        if not last_sw.startswith('h'):
            dst_host = 'h2' if dst_ip == '10.0.0.2' else 'h1'
            out_port = get_out_port(net, last_sw, dst_host)
            if out_port:
                sw = net.get(last_sw)
                sw.cmd(
                    f'ovs-ofctl add-flow {last_sw} '
                    f'priority=200,'
                    f'ip,nw_src={src_ip},nw_dst={dst_ip},'
                    f'actions=output:{out_port}'
                )


# ─── Measurements ────────────────────────────────────────────────────────────

def measure_latency(h1, h2, count=10):
    """
    Measure round-trip latency using ping.
    Returns avg RTT in ms, or None if failed.
    """
    output = h1.cmd(f'ping -c {count} -i 0.1 10.0.0.2 2>&1')

    # Parse: rtt min/avg/max/mdev = X/X/X/X ms
    match = re.search(
        r'rtt min/avg/max/mdev = [\d.]+/([\d.]+)/[\d.]+/[\d.]+ ms',
        output
    )
    if match:
        return float(match.group(1))

    # Fallback: check if any pings succeeded
    if '0 received' in output or 'Network unreachable' in output:
        print(f"    Ping failed. Output:\n{output[:300]}")
        return None

    return None


def measure_throughput(h1, h2, duration=8):
    """
    Measure TCP throughput using iperf3.
    Returns throughput in Mbps, or None if failed.
    """
    # Start server
    h2.cmd('pkill -f iperf3 2>/dev/null; sleep 0.5')
    h2.cmd('iperf3 -s -D --one-off 2>/dev/null')
    time.sleep(1)

    # Run client
    output = h1.cmd(f'iperf3 -c 10.0.0.2 -t {duration} -J 2>&1')

    # Try JSON parse
    try:
        data = json.loads(output)
        bps  = data['end']['sum_received']['bits_per_second']
        return bps / 1e6
    except (json.JSONDecodeError, KeyError):
        pass

    # Fallback: text parse
    match = re.search(r'([\d.]+)\s+Mbits/sec\s+\S+\s+receiver', output)
    if match:
        return float(match.group(1))

    match = re.search(r'([\d.]+)\s+Gbits/sec\s+\S+\s+receiver', output)
    if match:
        return float(match.group(1)) * 1000

    print(f"    iperf3 parse failed. Output snippet:\n{output[:300]}")
    return None


def measure_packet_loss(h1, h2, count=20):
    """
    Measure packet loss % using ping.
    """
    output = h1.cmd(f'ping -c {count} -i 0.05 10.0.0.2 2>&1')
    match  = re.search(r'(\d+)% packet loss', output)
    if match:
        return float(match.group(1))
    return None


# ─── Run one experiment ──────────────────────────────────────────────────────

def run_experiment(routing, flows, label):
    """
    Spin up a fresh Mininet network, install routing,
    run measurements, tear down, return results.
    """

    print(f"\n{'─'*50}")
    print(f"  Experiment: {label}")
    print(f"{'─'*50}")

    net = create_network()
    net.start()
    time.sleep(2)  # let OVS settle

    # Clear any auto-installed flows
    clear_flows(net)
    time.sleep(0.5)

    # Install routing rules
    install_routing(net, routing, flows)
    time.sleep(1)

    h1 = net.get('h1')
    h2 = net.get('h2')

    # ── Connectivity check ────────────────────────────────────────────────
    print(f"\n  Connectivity check (ping 3 packets)...")
    loss = h1.cmd('ping -c 3 -W 2 10.0.0.2 2>&1')
    if '3 received' in loss or '2 received' in loss or '1 received' in loss:
        print(f"  ✓ Connectivity OK")
    else:
        print(f"  ✗ Connectivity FAILED — check OpenFlow rules")
        print(f"    Ping output: {loss[:200]}")
        net.stop()
        return {'latency_ms': None, 'throughput_mbps': None,
                'packet_loss_pct': None, 'connected': False}

    # ── Latency ───────────────────────────────────────────────────────────
    print(f"  Measuring latency...")
    latency = measure_latency(h1, h2, count=20)
    print(f"  Avg RTT: {latency} ms")

    # ── Packet loss ───────────────────────────────────────────────────────
    print(f"  Measuring packet loss...")
    loss_pct = measure_packet_loss(h1, h2, count=30)
    print(f"  Packet loss: {loss_pct}%")

    # ── Throughput ────────────────────────────────────────────────────────
    print(f"  Measuring throughput (iperf3, 8 seconds)...")
    throughput = measure_throughput(h1, h2, duration=8)
    print(f"  Throughput: {throughput:.1f} Mbps"
          if throughput else "  Throughput: measurement failed")

    net.stop()
    time.sleep(3)  # wait before next experiment to clean up OVS state

    return {
        'latency_ms':      latency,
        'throughput_mbps': throughput,
        'packet_loss_pct': loss_pct,
        'connected':       True,
    }


# ─── Main ────────────────────────────────────────────────────────────────────

if __name__ == '__main__':

    setLogLevel('warning')

    print("=" * 60)
    print("MININET INTEGRATION — REAL NETWORK MEASUREMENT")
    print("=" * 60)

    # ── Compute routing decisions ─────────────────────────────────────────
    print("\nComputing routing decisions from QUBO/NetworkX...")

    G               = build_dcn_topology()
    flows           = define_flows()
    candidate_paths = generate_all_candidate_paths(G, flows, k=3)
    link_index      = build_link_path_index(candidate_paths)

    Q, Q_dict, var_index, var_list, lam = build_qubo(
        G, flows, candidate_paths, link_index
    )

    best_sample, best_energy, _ = solve_with_sa(Q_dict, num_reads=2000)
    routing_qa, feasible = decode_solution(
        best_sample, var_list, candidate_paths, flows
    )
    routing_ospf = solve_ospf(G, flows)

    print(f"  QA routing  : feasible={feasible}, energy={best_energy:.4f}")
    print(f"  OSPF routing: computed")

    print("\nQA routing decision:")
    for fid, a in routing_qa.items():
        if a:
            print(f"  Flow {fid}: {' → '.join(a['path_info']['nodes'])}")

    print("\nOSPF routing decision:")
    for fid, a in routing_ospf.items():
        if a:
            print(f"  Flow {fid}: {' → '.join(a['path_info']['nodes'])}")

    # ── Run Mininet experiments ────────────────────────────────────────────
    results = {}
    results['QA/SA'] = run_experiment(routing_qa,   flows, "QA — Simulated Annealing")
    results['OSPF']  = run_experiment(routing_ospf, flows, "OSPF — Dijkstra")

    # ── Print comparison table ─────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("REAL NETWORK MEASUREMENT RESULTS (Mininet)")
    print("=" * 60)

    metrics_display = [
        ('latency_ms',      'Avg RTT Latency (ms)',    '{:.2f}'),
        ('throughput_mbps', 'TCP Throughput (Mbps)',   '{:.1f}'),
        ('packet_loss_pct', 'Packet Loss (%)',         '{:.1f}'),
    ]

    print(f"\n{'Metric':<30} {'QA/SA':>12} {'OSPF':>12}")
    print("-" * 56)

    for key, label, fmt in metrics_display:
        qa_val   = results['QA/SA'].get(key)
        ospf_val = results['OSPF'].get(key)

        qa_str   = fmt.format(qa_val)   if qa_val   is not None else 'N/A'
        ospf_str = fmt.format(ospf_val) if ospf_val is not None else 'N/A'

        print(f"{label:<30} {qa_str:>12} {ospf_str:>12}")

    # ── Verdict ───────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("VERDICT")
    print("=" * 60)

    qa_lat   = results['QA/SA'].get('latency_ms')
    ospf_lat = results['OSPF'].get('latency_ms')

    if qa_lat and ospf_lat:
        if qa_lat < ospf_lat:
            improvement = ((ospf_lat - qa_lat) / ospf_lat) * 100
            print(f"\nQA routing achieved {improvement:.1f}% lower latency than OSPF.")
        elif qa_lat == ospf_lat:
            print(f"\nQA and OSPF achieved identical latency on this topology.")
        else:
            diff = ((qa_lat - ospf_lat) / ospf_lat) * 100
            print(f"\nOSPF achieved {diff:.1f}% lower latency than QA on this instance.")

    qa_tp   = results['QA/SA'].get('throughput_mbps')
    ospf_tp = results['OSPF'].get('throughput_mbps')

    if qa_tp and ospf_tp:
        if qa_tp > ospf_tp:
            improvement = ((qa_tp - ospf_tp) / ospf_tp) * 100
            print(f"QA routing achieved {improvement:.1f}% higher throughput than OSPF.")
        elif qa_tp == ospf_tp:
            print(f"QA and OSPF achieved identical throughput.")
        else:
            diff = ((ospf_tp - qa_tp) / ospf_tp) * 100
            print(f"OSPF achieved {diff:.1f}% higher throughput than QA on this instance.")

    print(f"\nNote: measurements are from a single-flow h1→h2 iperf3 test.")
    print(f"Full multi-flow experiments will be part of the thesis research.")