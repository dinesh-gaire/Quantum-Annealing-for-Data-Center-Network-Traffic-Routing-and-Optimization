# run_experiments.py   (Architecture layer 7: experiments and analysis)
# -----------------------------------------------------------------------------
#   python run_experiments.py                      scenario comparison (default)
#   python run_experiments.py --seeds 20           more repetitions
#   python run_experiments.py --lambda-sweep       penalty sensitivity study
#   python run_experiments.py --scaling            fat-tree scaling study
#   python run_experiments.py --embedding          Pegasus embedding estimate
#   python run_experiments.py --all
# Results: printed tables, CSV files and monochrome figures in ./results
# -----------------------------------------------------------------------------

import argparse, csv, os, time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from dcn_network import (build_nepal_dcn, build_fat_tree, generate_traffic_matrix,
                         print_topology_summary, print_flow_sample,
                         visualize_topology, servers_of)
from dcn_paths import generate_candidate_paths
from dcn_qubo import build_qubo, verify_qubo, exhaustive_check, congestion_direct
from dcn_baselines import route_ospf, route_ecmp, route_gff, route_sdn_greedy
from dcn_solvers import (solve_sa, solve_sa_tuned, solve_gurobi, local_refine,
                         estimate_embedding)
from dcn_metrics import compute_metrics

OUT = 'results'
METHODS = ['OSPF', 'ECMP', 'Hedera-GFF', 'SDN-Greedy', 'QUBO-SA', 'QUBO-SA+LS']
HATCH = {'OSPF': '', 'ECMP': '//', 'Hedera-GFF': '\\\\', 'SDN-Greedy': 'xx',
         'QUBO-SA': '..', 'QUBO-SA+LS': 'oo', 'Gurobi': '--'}
GRAY = {'OSPF': '#ffffff', 'ECMP': '#e0e0e0', 'Hedera-GFF': '#c0c0c0',
        'SDN-Greedy': '#a0a0a0', 'QUBO-SA': '#707070', 'QUBO-SA+LS': '#404040',
        'Gurobi': '#000000'}
_gurobi_ok = {'flag': True}


def evaluate_instance(G, flows, k, reads, sweeps, seed, use_gurobi, gurobi_limit=30):
    cands = generate_candidate_paths(G, flows, k=k)
    out = {}

    def add(name, routing, t):
        m = compute_metrics(G, flows, routing)
        m['time_s'] = t
        out[name] = m

    for name, fn in (('OSPF', lambda: route_ospf(G, flows)),
                     ('ECMP', lambda: route_ecmp(G, flows)),
                     ('Hedera-GFF', lambda: route_gff(G, flows, cands)),
                     ('SDN-Greedy', lambda: route_sdn_greedy(G, flows, cands))):
        t0 = time.perf_counter()
        r = fn()
        add(name, r, time.perf_counter() - t0)

    tight = build_qubo(G, flows, cands, 'tight')
    s = solve_sa_tuned(G, flows, cands, tight['lam'], num_reads=reads,
                       num_sweeps=sweeps, seed=seed)
    add('QUBO-SA', s['routing'], s['time_s'])
    out['QUBO-SA']['n_vars'] = tight['n']
    out['QUBO-SA']['lambda_fraction'] = s['lambda_fraction']
    t0 = time.perf_counter()
    refined, _ = local_refine(G, flows, cands, s['choice'])
    add('QUBO-SA+LS', refined, s['time_s'] + time.perf_counter() - t0)

    if use_gurobi and _gurobi_ok['flag']:
        g = solve_gurobi(G, flows, cands, time_limit=gurobi_limit)
        if g is None:
            _gurobi_ok['flag'] = False
            print('  (Gurobi unavailable or model too large for the licence; '
                  'reference = best known over all methods)')
        else:
            add('Gurobi', g['routing'], g['time_s'])
            out['Gurobi']['optimal'] = g['optimal']

    best = min(v['congestion'] for v in out.values())
    for v in out.values():
        v['gap_pct'] = 100.0 * (v['congestion'] - best) / best if best > 0 else 0.0
    return out


def mean_std(rows, key):
    a = np.array([r[key] for r in rows])
    return a.mean(), a.std()


# ---------------------------------------------------------------- experiments
def experiment_verification():
    print('\n' + '=' * 70 + '\nSTEP 1  FORMULATION CORRECTNESS\n' + '=' * 70)
    G = build_nepal_dcn()
    flows = generate_traffic_matrix(G, 'business_hours', seed=1, verbose=False)
    cands = generate_candidate_paths(G, flows, k=4)
    for mode in ('tight', 'conservative'):
        q = build_qubo(G, flows, cands, mode)
        err = verify_qubo(G, flows, cands, q)
        print(f'  [{mode:12s}] {q["n"]} variables, lambda = {q["lam"]:8.3f}, '
              f'max |E(x) - (C(x) - lambda F)| over 300 random routings = {err:.2e}')
    small = flows[:6]
    c2 = generate_candidate_paths(G, small, k=3)
    for mode in ('tight', 'conservative'):
        r = exhaustive_check(G, small, c2, mode)
        print(f'  [{mode:12s}] exhaustive search over 2^{r["n_vars"]} vectors: '
              f'minimum is feasible = {r["min_energy_is_feasible"]}, '
              f'QUBO optimum {r["qubo_min_congestion"]:.6f} vs brute force '
              f'{r["bruteforce_min_congestion"]:.6f}, match = {r["match"]}')


def experiment_scenarios(seeds, k, reads, sweeps, use_gurobi):
    print('\n' + '=' * 70 + '\nSTEP 2  SCENARIO COMPARISON (GIDC-scale model)\n' + '=' * 70)
    os.makedirs(OUT, exist_ok=True)
    G = build_nepal_dcn()
    summary, csv_rows = {}, []
    for scen in ('off_peak', 'business_hours', 'peak_overload'):
        runs = []
        for seed in range(seeds):
            flows = generate_traffic_matrix(G, scen, seed=seed, verbose=False)
            if seed == 0:
                print(f"\n--- {scen}: {len(flows)} flows, total demand "
                      f"{sum(f['demand'] for f in flows):.2f} Gbps ---")
            res = evaluate_instance(G, flows, k, reads, sweeps, seed, use_gurobi)
            runs.append(res)
            for m, v in res.items():
                csv_rows.append(dict(scenario=scen, seed=seed, method=m, **v))
        names = [m for m in METHODS + ['Gurobi'] if m in runs[0]]
        summary[scen] = {m: [r[m] for r in runs] for m in names}
        print(f"\n  {'Method':<12}{'MaxUtil %':>16}{'Congestion':>16}"
              f"{'Overl.links':>12}{'Overl.Gbps':>11}{'Gap %':>8}{'Time s':>9}")
        for m in names:
            rows = summary[scen][m]
            mu, su = mean_std(rows, 'max_util')
            mc, sc = mean_std(rows, 'congestion')
            print(f"  {m:<12}{mu*100:>9.1f} +-{su*100:>4.1f}{mc:>10.2f} +-{sc:>4.2f}"
                  f"{np.mean([r['n_overloaded'] for r in rows]):>12.1f}"
                  f"{np.mean([r['overload_gbps'] for r in rows]):>11.2f}"
                  f"{np.mean([r['gap_pct'] for r in rows]):>8.1f}"
                  f"{np.mean([r['time_s'] for r in rows]):>9.3f}")
        wins = sum(runs[i]['QUBO-SA']['congestion'] <
                   runs[i]['SDN-Greedy']['congestion'] - 1e-9 for i in range(seeds))
        winl = sum(runs[i]['QUBO-SA+LS']['congestion'] <=
                   runs[i]['SDN-Greedy']['congestion'] + 1e-9 for i in range(seeds))
        print(f'  QUBO-SA beats SDN-Greedy in {wins}/{seeds} instances; '
              f'QUBO-SA+LS matches or beats it in {winl}/{seeds}.')

    with open(f'{OUT}/scenario_results.csv', 'w', newline='') as fh:
        keys = sorted({k_ for r in csv_rows for k_ in r})
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader(); w.writerows(csv_rows)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    scens = list(summary)
    names = [m for m in METHODS if m in summary[scens[0]]]
    width = 0.8 / len(names)
    for ax, key, title, scale in ((axes[0], 'max_util', 'Maximum link utilisation (%)', 100),
                                  (axes[1], 'congestion', 'Congestion score', 1)):
        for j, m in enumerate(names):
            mu = [mean_std(summary[s][m], key)[0] * scale for s in scens]
            sd = [mean_std(summary[s][m], key)[1] * scale for s in scens]
            ax.bar(np.arange(len(scens)) + j * width, mu, width, yerr=sd,
                   color=GRAY[m], edgecolor='black', hatch=HATCH[m], label=m,
                   capsize=2, linewidth=0.8)
        ax.set_xticks(np.arange(len(scens)) + width * (len(names) - 1) / 2)
        ax.set_xticklabels([s.replace('_', ' ') for s in scens])
        ax.set_title(title + ' (lower is better)')
        ax.grid(axis='y', linestyle=':', color='gray')
    axes[0].axhline(100, color='black', linestyle='--', linewidth=1)
    axes[0].legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(f'{OUT}/scenario_comparison.png', dpi=150, facecolor='white')
    plt.close(fig)
    print(f'\n  Saved {OUT}/scenario_results.csv and {OUT}/scenario_comparison.png')


def experiment_lambda_sweep(seeds, k, reads, sweeps):
    print('\n' + '=' * 70 + '\nSTEP 3  PENALTY (LAMBDA) SENSITIVITY\n' + '=' * 70)
    os.makedirs(OUT, exist_ok=True)
    G = build_nepal_dcn()
    fracs = [0.05, 0.1, 0.15, 0.25, 0.4, 0.6, 1.0, 2.0, 4.0]
    table = {f: {'cong': [], 'feas': []} for f in fracs}
    for seed in range(seeds):
        flows = generate_traffic_matrix(G, 'business_hours', seed=seed, verbose=False)
        cands = generate_candidate_paths(G, flows, k=k)
        tight = build_qubo(G, flows, cands, 'tight')['lam']
        for fr in fracs:
            q = build_qubo(G, flows, cands, lambda_value=fr * tight)
            s = solve_sa(q, cands, num_reads=reads, num_sweeps=sweeps, seed=seed)
            table[fr]['feas'].append(s['feasible_fraction'])
            if not s['used_repair']:
                table[fr]['cong'].append(congestion_direct(G, flows, cands, s['choice']))
    print(f"\n  {'lambda / tight':>15}{'feasible reads':>16}{'congestion (feasible runs)':>29}")
    for fr in fracs:
        c = table[fr]['cong']
        txt = f'{np.mean(c):.3f} ({len(c)}/{seeds} runs)' if c else 'no feasible run'
        print(f'  {fr:>15.2f}{np.mean(table[fr]["feas"])*100:>15.0f}%{txt:>29}')
    fig, ax1 = plt.subplots(figsize=(7, 4.5))
    ax1.plot(fracs, [np.mean(table[f]['feas']) * 100 for f in fracs], 'k--o',
             label='feasible reads (%)')
    ax1.set_xscale('log'); ax1.set_xlabel('lambda / tight bound')
    ax1.set_ylabel('feasible reads (%)')
    ax2 = ax1.twinx()
    xs = [f for f in fracs if table[f]['cong']]
    ax2.plot(xs, [np.mean(table[f]['cong']) for f in xs], 'k-s', label='congestion')
    ax2.set_ylabel('congestion score of feasible routings')
    ax1.set_title('Effect of the penalty coefficient on QUBO-SA')
    ax1.grid(True, linestyle=':', color='gray')
    plt.tight_layout()
    plt.savefig(f'{OUT}/lambda_sweep.png', dpi=150, facecolor='white')
    plt.close(fig)
    print(f'\n  Saved {OUT}/lambda_sweep.png')


def experiment_scaling(k, reads, sweeps, use_gurobi, seeds=3, k_max=8):
    print('\n' + '=' * 70 + '\nSTEP 4  SCALING ON k-ARY FAT-TREES\n' + '=' * 70)
    print('  A k-ary fat-tree has (k/2)^2 equal-cost paths between pods. ECMP hashes over')
    print('  all of them, so the optimisers need a candidate set that grows with the')
    print(f'  topology (up to {k_max} paths per flow here). More paths means more QUBO variables.')
    os.makedirs(OUT, exist_ok=True)
    print(f"\n  {'fat-tree':>9}{'servers':>9}{'flows':>7}{'paths':>6}{'QUBO vars':>10}{'density':>9}"
          f"{'SA time s':>11}{'ECMP cong':>11}{'Greedy cong':>12}{'SA cong':>9}{'SA+LS':>8}")
    rows = []
    for kk in (4, 6, 8, 10):
        G = build_fat_tree(kk)
        n_srv = len(servers_of(G))
        n_flows = int(0.6 * n_srv)
        k_c = min(k_max, (kk // 2) ** 2)
        acc = []
        for seed in range(seeds):
            flows = generate_traffic_matrix(G, 'business_hours', seed=seed,
                                            n_flows=n_flows, rack_weights={},
                                            verbose=False)
            acc.append(evaluate_instance(G, flows, k_c, reads, sweeps, seed, use_gurobi))
            cands = generate_candidate_paths(G, flows, k=k_c)
            q = build_qubo(G, flows, cands, 'tight')
        a = lambda m, key: np.mean([r[m][key] for r in acc])
        print(f"  {'k='+str(kk):>9}{n_srv:>9}{len(flows):>7}{k_c:>6}{q['n']:>10}{q['density']:>9.3f}"
              f"{a('QUBO-SA','time_s'):>11.2f}{a('ECMP','congestion'):>11.2f}"
              f"{a('SDN-Greedy','congestion'):>12.2f}{a('QUBO-SA','congestion'):>9.2f}"
              f"{a('QUBO-SA+LS','congestion'):>8.2f}")
        rows.append(dict(k=kk, servers=n_srv, flows=len(flows), qubo_vars=q['n'],
                         density=q['density'], sa_time=a('QUBO-SA', 'time_s'),
                         ecmp=a('ECMP', 'congestion'), greedy=a('SDN-Greedy', 'congestion'),
                         sa=a('QUBO-SA', 'congestion'), sa_ls=a('QUBO-SA+LS', 'congestion')))
    with open(f'{OUT}/scaling_results.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print(f'\n  Saved {OUT}/scaling_results.csv')


def experiment_embedding(k):
    print('\n' + '=' * 70 + '\nSTEP 5  PEGASUS EMBEDDING ESTIMATE (offline)\n' + '=' * 70)
    G = build_nepal_dcn()
    for scen in ('off_peak', 'business_hours'):
        flows = generate_traffic_matrix(G, scen, seed=0, verbose=False)
        cands = generate_candidate_paths(G, flows, k=k)
        q = build_qubo(G, flows, cands, 'tight')
        try:
            r = estimate_embedding(q, timeout=60)
        except ImportError:
            print('  dwave-ocean-sdk not installed (pip install dwave-ocean-sdk)')
            return
        if r['success']:
            print(f"  {scen:15s}: {r['logical']} logical variables -> "
                  f"{r['physical']} physical qubits (mean chain {r['mean_chain']:.1f}, "
                  f"max chain {r['max_chain']}), search {r['time_s']:.0f}s")
        else:
            print(f"  {scen:15s}: {r['logical']} logical variables: NO embedding found "
                  f"on Pegasus P16 within the time limit; use the hybrid solver or "
                  f"reduce k / flows")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', type=int, default=10)
    ap.add_argument('--k', type=int, default=4, help='candidate paths per flow')
    ap.add_argument('--reads', type=int, default=100)
    ap.add_argument('--sweeps', type=int, default=2000)
    ap.add_argument('--no-gurobi', action='store_true')
    ap.add_argument('--lambda-sweep', action='store_true')
    ap.add_argument('--scaling', action='store_true')
    ap.add_argument('--embedding', action='store_true')
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    G = build_nepal_dcn()
    print_topology_summary(G)
    visualize_topology(G, f'{OUT}/nepal_dcn_topology.png')
    experiment_verification()
    experiment_scenarios(a.seeds, a.k, a.reads, a.sweeps, not a.no_gurobi)
    if a.lambda_sweep or a.all:
        experiment_lambda_sweep(max(3, a.seeds // 2), a.k, a.reads, a.sweeps)
    if a.scaling or a.all:
        experiment_scaling(a.k, a.reads, a.sweeps, not a.no_gurobi)
    if a.embedding or a.all:
        experiment_embedding(a.k)
