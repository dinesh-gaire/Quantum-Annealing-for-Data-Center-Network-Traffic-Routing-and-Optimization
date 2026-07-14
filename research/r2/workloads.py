"""Small, offline readers for the pinned development ranges only."""
import csv
import hashlib
import json
import struct
import zlib
from collections import Counter, defaultdict
from io import StringIO

from sources import LOCAL


def facebook():
    meta = json.loads((LOCAL / "fb24_A.json").read_text())
    # Discard an incomplete final line. A later timestamp must close the last window.
    data = (LOCAL / "fb24.prefix").read_bytes().rsplit(b"\n", 1)[0]
    reader = csv.reader(StringIO(data.decode("ascii")))
    if next(reader) != ["timestamp", "packetLength", "srcRack", "dstRack"]:
        raise ValueError("Unexpected FastReChain schema")
    racks, ticks = set(), Counter()
    lengths, pairs, windows = Counter(), Counter(), [Counter() for _ in range(30)]
    previous = -1
    for row in reader:
        t, size, src, dst = map(int, row)
        if t < previous or size <= 0 or not (0 <= min(src, dst) <= max(src, dst) < meta["numRacks"]):
            raise ValueError("Invalid time, length or rack")
        previous = t
        if t >= 1800:
            break
        ticks[t] += 1
        lengths[size] += 1
        racks.update((src, dst))
        pairs[src, dst] += size
        if src != dst:
            windows[t // 60][src, dst] += size
    if previous < 1800 or not all(windows):
        raise ValueError("Insufficient development range")
    report = dict(metadata=meta, records=ticks.total(), observed_racks=len(racks),
                  empty_ticks=sorted(set(range(1800)) - ticks.keys()),
                  length_range=[min(lengths), max(lengths)],
                  records_above_9000=sum(n for size, n in lengths.items() if size > 9000),
                  weight_above_9000=sum(size*n for size, n in lengths.items() if size > 9000),
                  total_weight=pairs.total(), intra_weight=sum(n for (s,d), n in pairs.items() if s == d),
                  inter_pairs=sum(s != d for s, d in pairs))
    return report, windows


def coflows():
    with (LOCAL / "FB2010-1Hr-150-0.txt").open() as f:
        ports, count = map(int, next(f).split())
        times, ids, shuffles = [], set(), []
        n_mappers = 0
        for line in f:
            row = line.split()
            ident, arrival, m = map(int, row[:3])
            senders = list(map(int, row[3:3+m]))
            requests = [item.split(":") for item in row[4+m:]]
            if (m <= 0 or not requests or len(requests) != int(row[3+m]) or ident in ids
                    or any(not 0 <= i < ports for i in senders) or arrival < 0):
                raise ValueError("Invalid coflow")
            ids.add(ident)
            times.append(arrival)
            n_mappers += m
            for dest, mb in requests:
                if not (0 <= int(dest) < ports and float(mb) > 0):
                    raise ValueError("Invalid reducer")
                shuffles.append(float(mb))
    if len(ids) != count:
        raise ValueError("Coflow count mismatch")
    return dict(ports=ports, jobs=count, mapper_entries=n_mappers, reducer_entries=len(shuffles),
                arrival_range_ms=[min(times), max(times)], reducer_MB_range=[min(shuffles), max(shuffles)])


def prefix_tar_member(name):
    # These bounded gzip prefixes stop within the first tar member.
    raw = zlib.decompressobj(31).decompress((LOCAL / name).read_bytes(), 32 * 1024**2)
    size = int(raw[124:136].strip(b"\x00 "), 8)
    return raw[:100].split(b"\x00")[0].decode("ascii"), raw[512:512+size]


def transport(frame):
    """Parse packet metadata only. Ignore fragmented IPv4 and unsupported frames."""
    offset = 14
    while frame[offset-2:offset] in (b"\x81\x00", b"\x88\xa8"):
        offset += 4
    if frame[offset-2:offset] != b"\x08\x00":
        return "non_ipv4", None
    h = frame[offset:]
    if len(h) < 20 or h[0] >> 4 != 4 or h[0] & 15 < 5:
        return "invalid_ipv4", None
    if int.from_bytes(h[6:8], "big") & 0x3fff:
        return "fragment", None
    if h[9] not in (6, 17):
        return "other_protocol", None
    k = 4 * (h[0] & 15)
    if len(h) < k + 4 or int.from_bytes(h[2:4], "big") < k + 4:
        return "no_ports", None
    return ("tcp" if h[9] == 6 else "udp"), (h[12:16], h[16:20], h[9], h[k:k+4])


def pcap(site):
    member, data = prefix_tar_member(site + "_trace.tgz")
    if data[:4] != b"\xd4\xc3\xb2\xa1" or struct.unpack_from("<I", data, 20)[0] != 1:
        raise ValueError("Expected a microsecond little-endian Ethernet pcap")
    i, truncated, backwards = 24, 0, 0
    times, types, groups = [], Counter(), defaultdict(Counter)
    while i + 16 <= len(data):
        sec, usec, captured, original = struct.unpack_from("<IIII", data, i)
        i += 16
        if i + captured > len(data):
            break
        if captured > original or usec >= 1000000:
            raise ValueError("Invalid pcap record")
        now = sec * 1000000 + usec
        backwards += int(bool(times) and now < times[-1])
        times.append(now)
        truncated += captured < original
        kind, key = transport(data[i:i+captured])
        types[kind] += 1
        if key is not None:
            groups[sec][key] += original
        i += captured
    # Drop first and last partial seconds. Never export addresses or port numbers.
    start, stop = min(times)//1000000 + 1, max(times)//1000000
    windows = [groups[t] for t in range(start, stop)]
    report = dict(member=member, complete_records=len(times), categories=dict(types),
                  span_us=max(times)-min(times), time_reversals=backwards,
                  captured_shorter_than_original=truncated, interior_seconds=len(windows),
                  groups_per_second=[len(w) for w in windows])
    return report, windows


def mapped_groups(groups, n=18):
    """Hypothetical host placement for a granularity check. Group IDs are local."""
    def rack(host):
        return int.from_bytes(hashlib.sha256(b"placement-0:" + host).digest(), "big") % n

    result = []
    for group_id, ((src, dst, _, _), size) in enumerate(sorted(groups.items())):
        s, d = rack(src), rack(dst)
        if s != d:
            result.append((group_id, s, d, size))
    return result
