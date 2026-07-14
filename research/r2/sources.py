"""Retrieve pinned development inputs. Never extract or execute downloaded files."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
LOCAL = HERE / "local"
SOURCES = json.loads((HERE / "sources.json").read_text())


def verify(data, spec):
    if len(data) != spec["download_bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {spec['url']}")


def prepare(fetch=False):
    LOCAL.mkdir(exist_ok=True)
    for name, spec in SOURCES.items():
        path = LOCAL / name
        if not path.exists() and fetch:
            n = spec["download_bytes"]
            req = Request(spec["url"], headers={"Accept-Encoding": "identity"})
            partial = n < spec["total_bytes"]
            if partial:
                req.add_header("Range", f"bytes=0-{n-1}")
            with urlopen(req, timeout=120) as response:
                if partial and (response.status != 206 or response.headers.get("Content-Range")
                                != f"bytes 0-{n-1}/{spec['total_bytes']}"):
                    raise ValueError(f"Missing or unexpected range for {name}")
                data = response.read(n + 1)
            verify(data, spec)
            path.write_bytes(data)
        if not path.exists():
            raise FileNotFoundError(f"{name} missing. Run python3 sources.py first.")
        verify(path.read_bytes(), spec)


if __name__ == "__main__":
    prepare(fetch=True)
    print(f"Verified {len(SOURCES)} inputs in {LOCAL}")
