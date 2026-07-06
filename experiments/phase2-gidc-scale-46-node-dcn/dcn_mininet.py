# dcn_mininet.py   (Architecture layer 6: network emulation and measurement)
# -----------------------------------------------------------------------------
# Emulates the full GIDC-scale model (14 switches, 32 hosts) in Mininet, installs
# the routing computed by each method as per-flow OpenFlow rules, offers every
# flow's demand with iperf3 (UDP, fixed rate) and measures per-flow loss.
#
# Differences from the earlier two-host prototype (these explain why QA and OSPF
# gave identical numbers there):
#   * ALL flows run simultaneously, so links are genuinely shared.
#   * Switches use fail-mode 'secure' and no controller: the installed rules are
#     the only forwarding logic. With the default 'standalone' mode, Open vSwitch
#     falls back to a learning switch when no controller answers, and the
#     routing decision is not enforced.
#   * Each flow has its own UDP/TCP destination port, so two flows between the
#     same pair of hosts can take different paths.
#   * Capacities are scaled down by --scale (1 Gbps becomes 50 Mbps at 0.05) so a
#     laptop CPU can emulate the network; demands are scaled by the same factor.
#     Absolute rates are therefore not meaningful, loss ratios between methods are.
#
# Run (needs root, use the full path of your conda python):
#   sudo /home/USER/anaconda3/envs/ENV/bin/python dcn_mininet.py \
#        --scenario off_peak --methods ospf ecmp gff sdn qubo
# -----------------------------------------------------------------------------

import argparse, csv, json, os, sys, time

from dcn_network import build_nepal_dcn, generate_traffic_matrix, servers_of
from dcn_paths import generate_candidate_paths
from dcn_qubo import build_qubo
from dcn_baselines import route_ospf, route_ecmp, route_gff, route_sdn_greedy
from dcn_solvers import solve_sa_tuned, local_refine
from dcn_metrics import compute_metrics

sys.path.append('/usr/lib/python3/dist-packages')       # system-wide Mininet
from mininet.net import Mininet
from mininet.node import OVSSwitch
from mininet.link import TCLink
from mininet.log import setLogLevel
from mininet.clean import cleanup

BASE_PORT = 5300


def compute_routing(method, G, flows, cands, qubo_lambda):
    if method == 'ospf':
        return route_ospf(G, flows)
    if method == 'ecmp':
        return route_ecmp(G, flows)
    if method == 'gff':
        return route_gff(G, flows, cands)
    if method == 'sdn':
        return route_sdn_greedy(G, flows, cands)
    s = solve_sa_tuned(G, flows, cands, qubo_lambda)
    if method == 'qubo':
        return s['routing']
    if method == 'qubo_ls':
        return local_refine(G, flows, cands, s['choice'])[0]
    raise ValueError(method)


def build_mininet(G, scale):
    net = Mininet(controller=None, switch=OVSSwitch, link=TCLink,
                  autoSetMacs=False, autoStaticArp=True)
    switches = sorted(n for n, d in G.nodes(data=True) if d['layer'] != 'server')
    for i, n in enumerate(switches, start=1):
        net.addSwitch(n, dpid=f'{i:016x}', failMode='secure')
    ip_of = {}
    for i, s in enumerate(sorted(servers_of(G)), start=1):
        ip_of[s] = f'10.0.0.{i}'
        net.addHost(s, ip=f'10.0.0.{i}/24', mac=f'00:00:00:00:00:{i:02x}')
    for u, v, d in G.edges(data=True):
        net.addLink(net.get(u), net.get(v), bw=d['capacity'] * 1000.0 * scale,
                    delay=f"{d['latency']}ms")
    return net, ip_of


def port_towards(net, sw_name, nbr_name):
    sw, nbr = net.get(sw_name), net.get(nbr_name)
    link = net.linksBetween(sw, nbr)[0]
    intf = link.intf1 if link.intf1.node == sw else link.intf2
    return sw.ports[intf]


def add_rule(net, sw_name, rule):
    net.get(sw_name).cmd(f'ovs-ofctl add-flow {sw_name} "{rule}"')


def install_routing(net, flows, routing, ip_of):
    for sw in net.switches:
        sw.cmd(f'ovs-ofctl del-flows {sw.name}')
    for f in flows:
        nodes = routing[f['id']]['nodes']
        port = BASE_PORT + f['id']
        sip, dip = ip_of[f['src']], ip_of[f['dst']]
        for here, nxt in zip(nodes[1:-1], nodes[2:]):          # forward path
            p = port_towards(net, here, nxt)
            for proto in ('udp', 'tcp'):
                add_rule(net, here, f'priority=200,{proto},nw_src={sip},nw_dst={dip},'
                                    f'tp_dst={port},actions=output:{p}')
        rev = nodes[::-1]
        for here, nxt in zip(rev[1:-1], rev[2:]):              # return traffic
            p = port_towards(net, here, nxt)
            add_rule(net, here, f'priority=150,ip,nw_src={dip},nw_dst={sip},'
                                f'actions=output:{p}')


def run_method(method, G, flows, routing, scale, duration):
    print(f'\n--- emulating {method} ({len(flows)} flows, {duration}s) ---')
    net, ip_of = build_mininet(G, scale)
    net.start()
    time.sleep(2)
    install_routing(net, flows, routing, ip_of)
    for f in flows:
        net.get(f['dst']).cmd(f"iperf3 -s -p {BASE_PORT + f['id']} -1 -D")
    time.sleep(2)
    for f in flows:
        rate = max(0.1, f['demand'] * 1000.0 * scale)
        net.get(f['src']).cmd(
            f"iperf3 -c {ip_of[f['dst']]} -p {BASE_PORT + f['id']} -u -b {rate:.2f}M "
            f"-l 1200 -t {duration} -J > /tmp/dcn_flow_{f['id']}.json 2>&1 &")
    time.sleep(duration + 8)

    offered = delivered = jitter_sum = 0.0
    lossy = failed = 0
    for f in flows:
        try:
            with open(f"/tmp/dcn_flow_{f['id']}.json") as fh:
                s = json.load(fh)['end']['sum']
            bps, loss = s['bits_per_second'], s['lost_percent']
            offered += bps
            delivered += bps * (1 - loss / 100.0)
            jitter_sum += s.get('jitter_ms', 0.0)
            lossy += loss > 1.0
        except Exception:
            failed += 1
    net.stop()
    time.sleep(2)
    ok = len(flows) - failed
    return {'method': method,
            'loss_pct': 100.0 * (1 - delivered / offered) if offered else float('nan'),
            'flows_lossy': lossy, 'flows_failed': failed,
            'mean_jitter_ms': jitter_sum / ok if ok else float('nan')}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--scenario', default='off_peak')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--scale', type=float, default=0.05)
    ap.add_argument('--duration', type=int, default=15)
    ap.add_argument('--k', type=int, default=4)
    ap.add_argument('--methods', nargs='+', default=['ospf', 'ecmp', 'gff', 'sdn', 'qubo'])
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit('Mininet needs root: run with sudo and the full path of the python binary.')
    setLogLevel('warning')
    cleanup()

    G = build_nepal_dcn()
    flows = generate_traffic_matrix(G, a.scenario, seed=a.seed)
    cands = generate_candidate_paths(G, flows, k=a.k)
    lam = build_qubo(G, flows, cands, 'tight')['lam']

    rows = []
    for m in a.methods:
        routing = compute_routing(m, G, flows, cands, lam)
        model = compute_metrics(G, flows, routing)
        r = run_method(m, G, flows, routing, a.scale, a.duration)
        r.update(model_max_util_pct=100 * model['max_util'],
                 model_congestion=model['congestion'],
                 model_overloaded_links=model['n_overloaded'])
        rows.append(r)

    print('\n' + '=' * 78)
    print(f"{'method':<9}{'measured loss %':>16}{'lossy flows':>12}{'jitter ms':>10}"
          f"{'model max util %':>18}{'model congestion':>18}")
    for r in rows:
        print(f"{r['method']:<9}{r['loss_pct']:>16.2f}{r['flows_lossy']:>12}"
              f"{r['mean_jitter_ms']:>10.2f}{r['model_max_util_pct']:>18.1f}"
              f"{r['model_congestion']:>18.2f}")
    os.makedirs('results', exist_ok=True)
    with open('results/mininet_results.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print('Saved results/mininet_results.csv')
