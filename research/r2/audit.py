"""Build an offline example and measure possible interactions. No optimizer is run."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from statistics import median

from sources import HERE, LOCAL, prepare
from workloads import coflows, facebook, mapped_groups, pcap, prefix_tar_member
from topology import fabric_report, fat_routes, inventory, leaf_spine


def pick(seed, label, count):
    digest = hashlib.sha256(f"{seed}|{label}".encode()).digest()
    first = int.from_bytes(digest[:8], "big") % count
    second = (first + 1 + int.from_bytes(digest[8:16], "big") % (count-1)) % count
    return first, second


def choices(groups, fabric, seed):
    """Each record is (group_id, source_leaf, destination_leaf, weight)."""
    for label, s, d, w in groups:
        if fabric == "leaf":
            paths = [(f"L{s}", f"S{i}", f"L{d}") for i in range(4)]
        elif fabric == "fat":
            paths = list(fat_routes(s, d, 18))
        else:
            raise ValueError("Unknown fabric")
        i, j = pick(seed, label, len(paths))
        yield w, paths[i], paths[j]


def interactions(routes):
    """Count joint opportunities exactly for the supplied alternatives, using integers."""
    loads, changes, incidence = Counter(), [], defaultdict(list)
    for weight, initial, alternative in routes:
        old = set(zip(initial, initial[1:]))
        new = set(zip(alternative, alternative[1:]))
        for edge in old:
            loads[edge] += weight
        diff = {edge: weight for edge in new-old}
        diff.update({edge: -weight for edge in old-new})
        changes.append(diff)
    marginal = [sum(v*(2*loads[e]+v) for e,v in diff.items()) for diff in changes]
    nonzero = negative = joint = best_joint = 0
    for i, diff in enumerate(changes):
        coupling = Counter()
        for e, delta in diff.items():
            for j, previous in incidence[e]:
                coupling[j] += 2 * delta * previous
            incidence[e].append((i, delta))
        for j, interaction in coupling.items():
            nonzero += interaction != 0
            negative += interaction < 0
            if interaction < 0 and marginal[i] >= 0 and marginal[j] >= 0:
                gain = -marginal[i]-marginal[j]-interaction
                if gain > 0:
                    joint += 1
                    best_joint = max(gain, best_joint)
    n = len(changes)
    return dict(groups=n, pairs=n*(n-1)//2, nonzero=nonzero, negative=negative,
                single_improving=sum(m < 0 for m in marginal), joint_only=joint,
                best_single_gain=max(0, -min(marginal, default=0)),
                best_joint_only_gain=best_joint)


def rack_groups(window):
    return [(f"{s}>{d}", s, d, w) for (s, d), w in sorted(window.items())]


def instance(window, n=155, seed=0):
    groups = rack_groups(window)
    outgoing, incoming = Counter(), Counter()
    for _, s, d, w in groups:
        outgoing[s] += w
        incoming[d] += w
    # The busiest leaf direction offers 80% of its four equal uplinks in aggregate.
    cap = max(max(outgoing.values()), max(incoming.values())) * 5/16
    demands = []
    for (label, s, d, w), (_, old, alt) in zip(groups, choices(groups, "leaf", seed), strict=True):
        demands.append(dict(id=label, source=f"L{s}", destination=f"L{d}", weight=w,
                            incumbent=old, alternative=alt))
    return dict(input="fb24.prefix", ticks=[0, 60], interval="half-open", seed=seed,
                weight_unit="sum of recorded packetLength", directed_capacity=cap,
                physical_links_full_duplex=leaf_spine(n), demands=demands)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def summarize(rows):
    keys = ["groups", "nonzero", "negative", "single_improving", "joint_only"]
    return dict(observations=len(rows), with_joint=sum(x["joint_only"] > 0 for x in rows),
                joint_beats_single=sum(x["best_joint_only_gain"] > x["best_single_gain"] for x in rows),
                ranges={k:[min(x[k] for x in rows), median(x[k] for x in rows),
                           max(x[k] for x in rows)] for k in keys})


def main():
    prepare()
    fb, windows = facebook()
    demo = instance(windows[0])
    write_json(LOCAL / "instance.json", demo)
    member, sql = prefix_tar_member("unv1.sql.tgz")
    first = sql.splitlines()[0].decode("ascii")
    report = dict(facebook=fb, coflows=coflows(), modeled=fabric_report(),
                  topologies={site: inventory(site+".cdp.txt") for site in ["unv1","unv2","prv1"]},
                  snmp=dict(member=member, first_insert_fields=first.split("(")[1].split(")")[0]),
                  example=dict(groups=len(demo["demands"]), weight=windows[0].total(),
                               capacity=demo["directed_capacity"],
                               sha256=hashlib.sha256((LOCAL/"instance.json").read_bytes()).hexdigest()))
    rows = []
    for site in ("univ1", "univ2"):
        report[site], intervals = pcap(site)
        for t, period in enumerate(intervals):
            groups = mapped_groups(period)
            stats = interactions(choices(groups, "leaf", 0))
            rows.append(dict(workload=site, fabric="leaf", window=t, seed=0, **stats))
    for idx, window in enumerate(windows):
        groups = rack_groups(window)
        for fabric in ("leaf", "fat"):
            for seed in range(3):
                stats = interactions(choices(groups, fabric, seed))
                rows.append(dict(workload="fb24", fabric=fabric, window=idx, seed=seed, **stats))
    with (HERE / "diagnostics.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    by_case = defaultdict(list)
    for row in rows:
        by_case[row["workload"]+"_"+row["fabric"]].append(row)
    report["diagnostics"] = {key:summarize(items) for key, items in by_case.items()}
    write_json(HERE / "quality.json", report)
    print("Wrote local/instance.json, quality.json and diagnostics.csv")


if __name__ == "__main__":
    main()
