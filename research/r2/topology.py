"""Physical-link inventory and equal-cost path counts for R2."""
from collections import Counter, defaultdict, deque
from itertools import combinations

from sources import LOCAL


def inventory(filename):
    links = Counter()
    ambiguous = 0
    for line in (LOCAL / filename).read_text().splitlines():
        if not line.strip():
            continue
        a, pa, b, pb = line.split()
        # Collapse reverse CDP reports only when both port names also match.
        links[tuple(sorted(((a, pa), (b, pb))))] += 1
        ambiguous += any(p.lower().startswith(("vlan", "null", "unrouted")) for p in (pa, pb))
    endpoints = Counter((a, b) for (a, _), (b, _) in links)
    adj = defaultdict(list)
    for (a, _), (b, _) in links:
        if not (a.startswith("b") or b.startswith("b")):
            adj[a].append(b)
            adj[b].append(a)
    racks = sorted(n for n in adj if n.startswith("e"))
    hist = Counter()
    for i, source in enumerate(racks):
        dist, ways, queue = {source: 0}, Counter({source: 1}), deque([source])
        while queue:
            u = queue.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    queue.append(v)
                if dist[v] == dist[u] + 1:
                    ways[v] += ways[u]
        hist.update(ways[x] for x in racks[i+1:])
    return dict(rows=links.total(), unique_port_pairs=len(links), internal_nodes=len(adj),
                internal_port_pairs=sum(map(len, adj.values()))//2, edge_labels=len(racks),
                extra_parallel_port_pairs=len(links)-len(endpoints), ambiguous_rows=ambiguous,
                unordered_edge_pair_shortest_path_counts=dict(sorted(hist.items())),
                internal_port_prefixes=dict(Counter(
                    p.rstrip("0123456789/-") for link in links
                    if not any(n.startswith("b") for n, _ in link) for _, p in link)))


def leaf_spine(n, spines=4):
    if n < 2 or spines < 2:
        raise ValueError("Need multiple leaves and paths")
    return [(f"L{r}", f"S{i}") for r in range(n) for i in range(spines)]


def fat_tree(k):
    """Return rack-to-aggregation and aggregation-to-core edges, omitting hosts."""
    if k < 4 or k % 2:
        raise ValueError("Use even k >= 4")
    h = k // 2
    links = []
    for pod in range(k):
        for a in range(h):
            agg = f"A{pod}.{a}"
            for i in range(h):
                links.extend([(f"L{pod*h+i}", agg), (agg, f"C{a}.{i}")])
    return links


def fat_routes(s, d, k):
    h = k // 2
    if s == d or not (0 <= min(s, d) <= max(s, d) < k*h):
        raise ValueError("Invalid rack pair")
    ps, pd = s // h, d // h
    for a in range(h):
        if ps == pd:
            yield (f"L{s}", f"A{ps}.{a}", f"L{d}")
        else:
            for j in range(h):
                yield (f"L{s}", f"A{ps}.{a}", f"C{a}.{j}", f"A{pd}.{a}", f"L{d}")


def fabric_report(n=155, k=18):
    leaf, fat = leaf_spine(n), fat_tree(k)
    h = k//2
    pairs = Counter(h if i//h == j//h else h*h for i,j in combinations(range(n), 2))
    return dict(leaf_spine=dict(leaves=n, spines=4, physical_links=len(leaf),
                                directed_links=2*len(leaf), paths_per_pair=4),
                fat_tree=dict(k=k, leaves=k*h, empty_leaves=k*h-n, switches=k*k+h*h,
                              physical_links=len(fat), directed_links=2*len(fat),
                              paths_per_assigned_pair=dict(pairs)))
