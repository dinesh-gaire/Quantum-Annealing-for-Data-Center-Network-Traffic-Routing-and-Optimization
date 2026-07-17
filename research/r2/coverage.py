"""Check development-window coverage, length sensitivity and aggregation."""
import csv
from collections import Counter

from audit import choices, interactions, rack_groups
from sources import HERE, LOCAL, prepare
from workloads import mapped_groups, pcap


def fb_rows():
    windows = [(Counter(), Counter(), Counter()) for _ in range(30)]
    with (LOCAL / "fb24.prefix").open() as f:
        reader = csv.reader(f)
        next(reader)
        for line in reader:
            t, w, s, d = map(int,line)
            if t >= 1800:
                break
            ticks, full, clipped = windows[t // 60]
            ticks[t] += 1
            if s != d:
                full[s,d] += w
                clipped[s,d] += min(w,9000)
    for i,(ticks, full, clipped) in enumerate(windows):
        largest = {k for k,_ in full.most_common(20)}
        matched = sum(k in largest for k,_ in clipped.most_common(20))
        yield dict(start_tick=60*i, occupied_ticks=len(ticks), records=ticks.total(),
                   inter_weight=full.total(), capped_inter_weight=clipped.total(),
                   active_pairs=len(full), sources=len({s for s,d in full}),
                   destinations=len({d for s,d in full}), top20_common_after_cap=matched)


def aggregation_rows():
    for site in ("univ1", "univ2"):
        _, windows = pcap(site)
        for idx, period in enumerate(windows):
            groups = mapped_groups(period)
            coarse = Counter()
            for _, s, d, w in groups:
                coarse[s,d] += w
            # Match paths exactly to isolate indivisibility. Every tuple of an
            # ordered pair shares the same initial and alternative path here.
            fine = [(f"{s}>{d}",s,d,w) for _,s,d,w in groups]
            for kind, items in [("tuple",fine), ("rack",rack_groups(coarse))]:
                if sum(item[-1] for item in items) != coarse.total():
                    raise ValueError("Volume changed when grouping")
                stats = interactions(choices(items, "leaf", 0))
                yield dict(site=site, window=idx, grouping=kind, original_weight=period.total(),
                           inter_weight=coarse.total(), **stats)


if __name__ == "__main__":
    prepare()
    for name, rows in [("coverage", list(fb_rows())), ("aggregation", list(aggregation_rows()))]:
        with (HERE / (name + ".csv")).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
