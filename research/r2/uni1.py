"""Replay observed tuple weights on a simplified UNI1 logical graph."""
from collections import defaultdict
import csv

from audit import interactions, pick
from sources import HERE, LOCAL, prepare
from workloads import pcap, mapped_groups


def neighbors():
    # Collapse physical parallels only for this explicit logical-route control.
    adjacency = defaultdict(set)
    for line in (LOCAL/"unv1.cdp.txt").read_text().splitlines():
        a, _, b, _ = line.split()
        for edge, core in ((a,b), (b,a)):
            if edge.startswith("es") and core.startswith("cr"):
                adjacency[edge].add(core)
    if set(adjacency) != {f"es{i}" for i in range(1,19)}:
        raise ValueError("Unexpected edge labels")
    return adjacency


def replay(adjacency, groups, seed):
    for label, s, d, size in groups:
        src, dst = f"es{s+1}", f"es{d+1}"
        common = sorted(adjacency[src] & adjacency[dst])
        if len(common) != 2:
            raise ValueError("Expected two distinct logical core choices")
        i, j = pick(seed, label, 2)
        yield size, (src,common[i],dst), (src,common[j],dst)


if __name__ == "__main__":
    prepare()
    adj = neighbors()
    _, windows = pcap("univ1")
    with (HERE/"uni1.csv").open("w",newline="") as f:
        for t, period in enumerate(windows):
            groups = mapped_groups(period)
            stats = interactions(replay(adj, groups, 0))
            row = dict(window=t, **stats)
            if t == 0:
                writer = csv.DictWriter(f, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
