"""Shared on-disk format for local warm Blender runs."""
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import platform
from statistics import median

PROTOCOL = "warm-v1"
ROUNDS = 3
THREADS = 6
SCRATCH = {"1 box": 25, "48 boxes": 25}
POSES = {"Scene read": 50, "Separate poses": 10, "Batched poses": 10}
HEADER = ["Task", "Round", "Sample", "Milliseconds"]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def signature(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def summary(values):
    return median(values), sorted(values)[math.ceil(.95 * len(values)) - 1]


def sidecar(path):
    return Path(str(path) + ".json")


def preflight(path):
    for target in (path, sidecar(path)):
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Refusing to overwrite {target}")
    path.parent.mkdir(parents=True, exist_ok=True)


def save(path, rows, version, workload, inputs, outputs):
    root = Path(__file__).parent
    metadata = dict(protocol=PROTOCOL, blender=version, threads=THREADS,
                    system=platform.system(), machine=platform.machine(),
                    python=platform.python_version(), workload=workload,
                    inputs=signature(inputs), outputs=signature(outputs),
                    code={name: digest(root / name) for name in
                          ("benchmark.py", "bench_data.py", "bpy_direct.py",
                           "_lite_blender_worker.py", "check_batch.py")})
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    metadata["csv_sha256"] = digest(path)
    with sidecar(path).open("x", encoding="utf-8") as output:
        print(json.dumps(metadata, sort_keys=True, indent=2), file=output)


def load(path):
    meta = json.loads(sidecar(path).read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or meta.get("protocol") != PROTOCOL:
        raise ValueError("Unknown run format")
    if meta.get("workload") not in ("scratch", "fixture", "scene"):
        raise ValueError("Unknown workload")
    counts = SCRATCH if meta["workload"] == "scratch" else SCRATCH | POSES
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta.get("csv_sha256"):
        raise ValueError(f"CSV checksum mismatch for {path}")
    rows = csv.reader(io.StringIO(raw.decode("utf-8")), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("Unexpected CSV columns")
    seen = set()
    values = defaultdict(list)
    for task, trial, sample, elapsed in rows:
        key = task, int(trial), int(sample)
        ms = float(elapsed)
        if (key in seen or not 1 <= key[1] <= ROUNDS or
                not 1 <= key[2] <= counts.get(task, 0) or not math.isfinite(ms) or ms <= 0):
            raise ValueError(f"Invalid or duplicate timing at {key}")
        seen.add(key)
        values[task].append(ms)
    if len(seen) != ROUNDS * sum(counts.values()):
        raise ValueError("Incomplete timing data")
    return meta, values


def compare(before, after):
    a, old = load(before)
    b, new = load(after)
    for key in ("workload", "inputs", "outputs", "blender", "threads", "system",
                "machine", "python"):
        if not a.get(key) or a[key] != b.get(key):
            raise ValueError(f"Incompatible runs: {key} differs or is missing")
    print("Milliseconds, before -> after. Negative changes mean less time.")
    for task in old:
        m, p = summary(old[task])
        n, q = summary(new[task])
        print(f"{task:16} median {m:.3f} -> {n:.3f} ({n/m-1:+.1%})  "
              f"p95 {p:.3f} -> {q:.3f} ({q/p-1:+.1%})  n={len(old[task])}")
