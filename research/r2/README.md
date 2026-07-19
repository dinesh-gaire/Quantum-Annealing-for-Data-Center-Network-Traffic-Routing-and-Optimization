# R2 reproducibility and source register

[Feasibility decision](../R2-data-feasibility.md) · [Source manifest](sources.json) · [Discovery queries](search.csv) · [Quality report](quality.json)

## Reproduce the audit

From the project root, with Python 3.12 and about 30 MiB of free disk space, run the following. Only the first step needs network access. All scripts use the Python standard library.

```sh
cd research/r2
python3 sources.py
python3 audit.py
python3 coverage.py
python3 uni1.py
python3 -m unittest -v
```

The fetcher pins GitHub versions and verifies SHA-256 and lengths, including for files already present. It requests leading byte ranges for four large objects. The two PCAP archives, one SQL archive and one large CSV prefix are deliberately incomplete. Keep the range boundaries fixed. If a server stops supporting ranges or changes content, investigate the new version before changing the manifest. Files bearing the original archive names in `local/` are prefixes. The raw GitHub `fb24_A.csv` is a Git LFS pointer. Its declared full-object SHA-256 is `85eba75a621b4b695759b0867893accafc1c05eedcff71f1bffcbd7fb885bd89`. Only the downloaded prefix was verified against its own recorded digest.

The offline audit parses inputs without executing downloaded code, loading SQL or unpacking archives to disk. The local cache and reconstructed routing instance are ignored by Git. Do not commit opaque host identifiers, raw traces or third-party files. The included summaries describe the development ranges. The diagnostics can take several minutes on one CPU core.

| Output | Meaning |
|---|---|
| `local/instance.json` | First 60 ticks of the Facebook derivative, all four spine choices implicit in the link list, a fixed current route and one candidate alternative per ordered rack pair. No host identifiers. |
| [quality.json](quality.json) | Source statistics, example checksum, topology summaries and diagnostic counts. Each range is minimum, median, maximum. |
| [coverage.csv](coverage.csv) | All 30 Facebook windows. The 9,000 cap is a sensitivity check. Ties in top-20 weight follow first appearance. |
| [diagnostics.csv](diagnostics.csv) | One row per workload, fabric, window and seed. FB window 0 starts at tick 0. University window 0 starts on the first whole second after the first packet timestamp. |
| [aggregation.csv](aggregation.csv) | A second check for university traces, holding placement, routes and inter-leaf weight fixed while changing the decision unit. |
| [uni1.csv](uni1.csv) | A logical two-core control derived from UNI1 adjacency and UNI1 tuple weights. Parallel ports are collapsed into one equal-capacity logical adjacency here only. |
| [test_r2.py](test_r2.py) | Six checks including independent objective recalculation for pairs, input integrity, reconstruction and path enumeration. |

For university samples the initial and alternate spines in diagnostics use a within-window tuple index. In aggregation they use the directed rack pair for both resolutions. These designs answer different questions. Never merge their counts.

## Source register

[Search history](search.csv) includes 31 public web searches. Counts are returned entries and include duplicates. The register prioritizes pair identity, timestamps, meaningful weight, path diversity, information about sampling, retrievability and reuse. This is a targeted feasibility screen. Public availability alone does not settle redistribution rights. All third-party data stay local.

| Source and access status | What was inspected | Decision and use conditions |
|---|---|---|
| [FastReChainEval](https://github.com/Jelefy/FastReChainEval/tree/fc486506e53e7e1b0a05b6c4bd2a3978110de543) · downloaded | [Processing code](https://github.com/Jelefy/FastReChainEval/blob/fc486506e53e7e1b0a05b6c4bd2a3978110de543/src/FB24RawDataProcessor.cpp), metadata, LFS pointer and 16 MiB prefix. The authors call it Facebook 2024 cluster A. | Primary conditional **rack-level** source. The repository has an [MIT license](https://github.com/Jelefy/FastReChainEval/blob/fc486506e53e7e1b0a05b6c4bd2a3978110de543/LICENSE). Upstream trace-specific terms were not verified. Cite both processing and source, confirm research and publication permissions before relying on it for submission, and distribute retrieval code only. |
| [Trace Collection](https://trace-collection.net/) · original download unavailable during audit | The [DC page](https://trace-collection.net/dc-traces/) linked by the derivative was inaccessible in the web reader and failed DNS resolution during direct retrieval. [Roy et al.](https://conferences.sigcomm.org/sigcomm/2015/pdf/papers/p123.pdf) describe an earlier Facebook monitoring system. | No verified original header data, collection rate, clock unit, precise date, sampling point or usage terms for this particular release. Do not transfer an older paper's sampling fraction to this file. Do not count the derivative and original as two independent sources. |
| [Benson IMC release](https://pages.cs.wisc.edu/~tbenson/IMC10_Data.html) · downloaded | Three topology files, 2 MiB each of UNI1 and UNI2 PCAP archives and UNI1 SQL archive, plus SQL schema. Actual ranges succeeded despite the site's older note about contacting the author. See [paper, measurement methodology and Table 3](https://pages.cs.wisc.edu/~tbenson/papers/Benson-IMC10.pdf). | University samples supply finer granularity. Limited observation points and missing endpoint-to-rack mapping. The page describes anonymized excerpts approved for publication. No explicit general redistribution license identified. Refer to the source and cite the paper. No PRV1 PCAP offered. |
| [Coflow benchmark](https://github.com/coflow/coflow-benchmark/tree/90fc587167b8501ecc42d581577a7d0fc8491c7e) · downloaded | Complete FB2010-1Hr-150-0 and README. Described as synthesized from a Facebook MapReduce cluster. Exact arrivals, rack-level mapper locations and reducer totals. | Stress-test option. Per-mapper contributions and active durations need a model. Cite Varys and Aalo as requested. No explicit redistribution grant identified in the inspected material. |
| [Meta Millisampler](https://github.com/facebookresearch/Millisampler-data) · schema reviewed | Host counters at 1 ms for 2,000 samples per run, anonymized rack and local host identifiers. | Burst calibration only. No complete sender–receiver matrix in the documented host log. Repository advertises MIT and requests citation of Ghabashneh et al., IMC 2022. |
| [FabricEval](https://github.com/s4c3/FabricEval) · documentation reviewed | Production-inspired network generation and [gravity matrices](https://shuoshuc.github.io/FabricEval/docs/tm/) at rack or aggregation block resolution. | Useful synthetic control and future scale test. Generated workloads cannot validate deployment. No external code or data imported. |
| [Alibaba Microservices 2022](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-microservices-v2022/README.md) · schema reviewed | Service calls, call rates, response times and resource use. | Converting calls to byte volumes, paths and rack placement requires several assumptions. Excluded. |
| [Microsoft Azure Public Dataset](https://github.com/Azure/AzurePublicDataset) · catalog reviewed | VM placement, function and inference workloads in the reviewed catalog. | No verified directional inter-rack byte trace with mapping among the entries reviewed. Excluded. |
| [CAIDA Internet packet traces](https://www.caida.org/catalog/datasets/passive_100g_dataset/) · discovery only | Internet traffic rather than internal DCN traffic. | Excluded. No restricted data requested or retrieved. |

## Reader and interpretation notes

- **Facebook.** Read complete ASCII records from the prefix until the first timestamp at or above 1,800. Validate order, positive lengths and zero-based rack bounds. Aggregate by ordered pair in half-open 60-tick windows. Keep repeated records since timestamps and rack IDs are too coarse to identify duplicate packets. Exclude same-rack traffic from fabric loads. The converter filters flagged intercluster and missing rack or pod labels, maps labels to integers, sorts records and subtracts the minimum timestamp. The repository reports omitted tail files. Neither elapsed seconds nor complete traffic coverage follow from that transformation.
- **Benson.** Read only complete records from the first tar member. Require little-endian microsecond Ethernet PCAP. Parse VLAN-tagged frames, unfragmented IPv4 TCP and UDP with available port fields. Count skipped records. Keep the original frame length field as weight even if capture bytes were truncated. Group by directional five-tuple per integer second, excluding both boundary seconds. This is an observed tuple within a window, with no guarantee of session completeness. Reversals are counted and records are binned by timestamp. Do not assume observed IPs are all internal or original addresses. Host placement uses a deterministic hash modulo 18 as a hypothetical replay. Same-leaf pairs are excluded, with totals before and after in aggregation.csv.
- **CDP.** A physical link candidate consists of both endpoint names and both port names, canonicalized for reversal. Remove border nodes labeled b when computing internal paths. Preserve parallel interfaces. Count undirected shortest paths between edge labels starting with e by breadth-first search, counting port-distinct paths. Interface prefixes can suggest nominal speeds. No operational speed, active bundle, failure state, spanning-tree policy or routability was verified. The SNMP insert prefix supplies per-interface counters, without origin–destination labels or a populated speed column in the inspected first insert.
- **Held-out data.** These tools process development data only. See the [split rules](../R2-data-feasibility.md#data-boundaries) before extending them.
