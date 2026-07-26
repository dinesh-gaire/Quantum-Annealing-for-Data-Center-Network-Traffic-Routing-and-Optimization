"""Check the R3 inequalities on tiny algebraic examples and the development summary."""
import csv
import json
from itertools import combinations, product
from math import comb
from pathlib import Path
from random import Random
from statistics import median

HERE = Path(__file__).resolve().parent


def assert_that(condition, message):
    if not condition:
        raise AssertionError(message)


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def check_example(u, cols, anchors):
    """Work in quarter units. Anchors store twice y. No floating point signs."""
    n = len(cols)
    ids = range(n)
    costs = {}
    for bits in product((0, 1), repeat=n):
        support = frozenset(i for i in ids if bits[i])
        load = [v + sum(cols[i][e] for i in support) for e, v in enumerate(u)]
        costs[support] = 4 * dot(load, load)
        h = sum(2*dot(u, cols[i])+dot(cols[i], cols[i]) for i in support)
        j = sum(2*dot(cols[i], cols[k]) for i, k in combinations(support, 2))
        assert_that(costs[support] == 4*(dot(u, u)+h+j), "QUBO expansion")
    checked = 0
    for b in range(1, n+1):
        valid = {s: c for s, c in costs.items() if len(s) <= b}
        optimum = min(valid.values())
        m = b-1
        lower = []
        for i in ids:
            others = [j for j in ids if j != i]
            forced = min(c for s, c in valid.items() if i in s)
            best = 0
            for p in anchors:
                g = [dot(p, col) for col in cols]
                linear = (4*dot(p, u) - dot(p, p) + 4*g[i]
                          + 4*sum(sorted(min(0, g[j]) for j in others)[:m]))
                residual = 0
                for e in range(len(u)):
                    r = 2*(u[e]+cols[i][e])-p[e]
                    lo = r+2*sum(sorted(min(0, cols[j][e]) for j in others)[:m])
                    hi = r+2*sum(sorted((max(0, cols[j][e]) for j in others), reverse=True)[:m])
                    residual += max(0, lo, -hi)**2
                best = max(best, linear+residual)
            assert_that(best <= forced and (b != 1 or best == forced), "Forced lower bound")
            lower.append(best)
        for k in range(b, n+1):
            # A predetermined retained group tests the conditional ordering claim.
            keep = {0}
            def floor(s):
                return min((lower[i] for i in ids if i not in s), default=float("inf"))
            ranked = keep.union(sorted(set(ids)-keep, key=lower.__getitem__)[:k-1])
            for active in combinations(ids, k):
                if keep.issubset(active):
                    assert_that(floor(active) <= floor(ranked), "Outside-bound ranking")
                restricted = min(c for s, c in valid.items() if s.issubset(active))
                assert_that(0 <= restricted-optimum <= max(0, restricted-floor(active)),
                            "Selection loss bound")
                checked += 1
    return checked


def check_numbers():
    config = json.loads((HERE/"design.json").read_text())
    main, dev, test, fb = (config[k] for k in ("primary", "development", "test", "facebook"))
    width, cap = main["width"], main["change_cap"]
    assert_that((width,cap) == (16,8) and sum(comb(width,j) for j in range(cap+1)) == 39203,
                "State count")
    strata = len(main["profiles"])*len(main["densities"])
    assert_that(strata == 4 and test["first_seed"] + strata*test["max_per_stratum"]
                <= test["stop_before"], "Controlled test boundary")
    ranges = [dev[k] for k in ("tuning", "validation", "precision_pilot")]
    assert_that(all(0 <= a < b <= 1000 and (b-a) % strata == 0 for a,b in ranges)
                and ranges[0][1] <= ranges[1][0] and ranges[1][1] <= ranges[2][0]
                and ranges[2][1] <= test["first_seed"], "Development split")
    assert_that(fb["development"][1] == fb["buffer"][0] < fb["buffer"][1] == fb["test"][0]
                and fb["test"][1]-fb["test"][0] == 420*fb["ticks_per_window"], "Trace split")
    expected = {"fb24": (90, 23.42, 0, 7), "univ1": (36, 60.07, 2, 11.5),
                "univ2": (10, 51.71, 0, 10)}
    with (HERE/"development.csv").open() as f:
        records = list(csv.DictReader(f))
    for name, target in expected.items():
        rows = [{k:int(v) for k,v in row.items() if k != "source"}
                for row in records if row["source"] == name]
        ratios = []
        for row in rows:
            p, g = row["independent_gain"], row["simultaneous_gain"]
            assert_that(row["positive_pairs"] > 0 and row["proposed"] == 8, "Batch selection")
            assert_that(p-g == row["conflict_cost"]-row["complementary_gain"], "Correction")
            ratios.append(100*(p-g)/p)
        result = (len(rows), round(median(ratios), 2), sum(r["simultaneous_gain"] < 0 for r in rows),
                  median(r["largest_component"] for r in rows))
        assert_that(result == target, name)
        if name == "fb24":
            assert_that({(r["window"], r["seed"]) for r in rows} ==
                        set(product(range(30), main["hash_seeds"])), "Hash coverage")
            assert_that(all(r["components"] > 1 and r["negative_pairs"] == 0 for r in rows),
                        "Interaction graph")
            assert_that(median(r["local_state_sum"] for r in rows) == 146, "Local state count")
    return len(records)


if __name__ == "__main__":
    rng = Random("R3 algebra examples only")
    checks = 0
    for n in range(1, 7):
        for _ in range(12):
            u = [rng.randint(10, 30) for _ in range(4)]
            cols = [[rng.randint(-1, 2) for _ in u] for _ in range(n)]
            anchors = [[2*v for v in u], [rng.randint(0, 60) for _ in u],
                       [2*v+a for v, a in zip(u, cols[0])]]
            checks += check_example(u, cols, anchors)
    print(f"Checked {checks} budget/support cases across 72 toy arrays and {check_numbers()} audit rows.")
