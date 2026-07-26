"""Design diagnostics on the R2 development inputs. No selector or solver training."""
import csv
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r2"))
from audit import choices, rack_groups
from sources import prepare
from workloads import facebook, mapped_groups, pcap


def blocks(adjacency):
    unseen = set(adjacency)
    sizes = []
    while unseen:
        frontier = [unseen.pop()]
        count = 0
        while frontier:
            u = frontier.pop()
            count += 1
            for v in adjacency[u]:
                if v in unseen:
                    unseen.remove(v)
                    frontier.append(v)
        sizes.append(count)
    return sizes


def inspect(groups, seed, width=16, budget=8):
    routes = list(choices(groups, "leaf", seed))
    loads = Counter()
    out, incoming = Counter(), Counter()
    moves = []
    for w, old, new in routes:
        s, via, d = old
        alt = new[1]
        delta = {(s, via): -w, (via, d): -w, (s, alt): w, (alt, d): w}
        moves.append(delta)
        loads[s, via] += w
        loads[via, d] += w
        out[s] += w
        incoming[d] += w
    # All four spines have equal capacity. Multiply by 4 for integer arithmetic.
    base = sum(v*v for v in loads.values())
    dispersion4 = 4*base - sum(v*v for c in (out, incoming) for v in c.values())
    h = [sum(a*(2*loads[e]+a) for e, a in col.items()) for col in moves]
    order = sorted(range(len(moves)), key=lambda i: (h[i], str(groups[i][0])))[:width]
    proposed = {i for i in order[:budget] if h[i] < 0}
    independent = -sum(h[i] for i in proposed)
    graph = {i: set() for i in order}
    pos, neg, penalty, bonus = 0, 0, 0, 0
    for i, j in combinations(order, 2):
        coupling = 2*sum(value*moves[j].get(e, 0) for e, value in moves[i].items())
        if coupling:
            graph[i].add(j)
            graph[j].add(i)
        if i in proposed and j in proposed:
            pos += coupling > 0
            neg += coupling < 0
            penalty += max(0, coupling)
            bonus += max(0, -coupling)
    sizes = blocks(graph)
    after = loads.copy()
    for i in proposed:
        after.update(moves[i])
    realized = base - sum(v*v for v in after.values())
    if realized != independent - penalty + bonus or dispersion4 < 4*realized:
        raise ValueError("Link reconstruction disagrees with the diagnostic")
    return dict(groups=len(groups), width=len(order), proposed=len(proposed),
                positive_pairs=pos, negative_pairs=neg, independent_gain=independent,
                conflict_cost=penalty, complementary_gain=bonus, simultaneous_gain=realized,
                four_times_dispersion=dispersion4, components=len(sizes),
                largest_component=max(sizes, default=0),
                local_state_sum=sum(2**m for m in sizes))


def rows():
    _, windows = facebook()
    for index, window in enumerate(windows):
        groups = rack_groups(window)
        for seed in range(3):
            yield dict(source="fb24", window=index, seed=seed, **inspect(groups, seed))
    for source in ("univ1", "univ2"):
        _, periods = pcap(source)
        for index, period in enumerate(periods):
            groups = mapped_groups(period)
            yield dict(source=source, window=index, seed=0, **inspect(groups, 0))


if __name__ == "__main__":
    prepare()
    records = list(rows())
    with (HERE/"development.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
