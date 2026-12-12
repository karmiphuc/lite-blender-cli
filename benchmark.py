"""Run a scratch geometry test and optionally sample a local scene."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import time

from bench_data import POSES, ROUNDS, SCRATCH, THREADS, digest, preflight, save, summary
from bpy_direct import Blender
from check_batch import create_fixture


def measure(session, names=None, frames=None):
    samples = {}
    expected = None

    def timed(task, fn, expected_result, before=None):
        values = []
        n = (SCRATCH if names is None else POSES)[task]
        for i in range(n + 2):
            if before:
                before()
            start = time.perf_counter_ns()
            result = fn()
            elapsed = (time.perf_counter_ns() - start) / 1e6
            if result != expected_result:
                raise ValueError(f"Unexpected result for {task}")
            if i >= 2:
                values.append(elapsed)
        samples[task] = values

    if names is None:
        for count in (1, 48):
            timed(f"{count} boxes" if count > 1 else "1 box",
                  lambda: session.boxes(count),
                  {"count": count, "end": 2 * (count - 1)}, session.clear_boxes)
            if session.inspect_boxes() != [
                [f"tile{i}", [i * 2, 0, 0], 8, 6, 1] for i in range(count)
            ]:
                raise ValueError("Invalid geometry or mesh sharing")
            session.clear_boxes()
    else:
        timed("Scene read", session.scene, session.scene())
        expected = session.heights(names, frames)
        timed("Separate poses", lambda: [
            session.heights(names, [f])[0] for f in frames], expected)
        timed("Batched poses", lambda: session.heights(names, frames), expected)
    return samples, expected


def summarize(samples):
    for label, values in samples.items():
        middle, p95 = summary(values)
        print(f"{label:20} {middle:9.3f} / {p95:9.3f} ms "
              f"(n={len(values)})")


def run(args):
    rows = []
    pooled = {}
    workload = "fixture" if args.fixture else "scene" if args.scene else "scratch"
    original = digest(args.scene) if args.scene else None
    reference = ({"total": 3, "last": 250}, [[1, -2], [12, 4], [24, 1]]) if args.fixture else None
    for trial in range(1, ROUNDS + 1):
        with Blender(threads=THREADS) as session:
            if trial == 1:
                version = session.version
                print("Blender", version, " | median / p95")
            if session.version != version:
                raise ValueError("Blender version changed between rounds")
            samples, _ = measure(session)
        if args.scene:
            with Blender(args.scene, threads=THREADS) as session:
                if session.version != version:
                    raise ValueError("Blender version changed between rounds")
                poses, heights = measure(session, args.names, args.frames)
                observed = (session.scene(), heights)
                if reference is not None and observed != reference:
                    raise ValueError("Scene or pose mismatch")
                reference = observed
                samples.update(poses)
        for task, times in samples.items():
            pooled.setdefault(task, []).extend(times)
            rows.extend((task, trial, i, t) for i, t in enumerate(times, 1))
    if args.scene and digest(args.scene) != original:
        raise ValueError("Input file changed during the benchmark")
    if args.csv:
        source = original if workload == "scene" else workload
        save(args.csv, rows, version, workload, [source, args.names, args.frames], reference)
    summarize(pooled)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path)
    parser.add_argument("--names", nargs="+")
    parser.add_argument("--frames", nargs="+", type=int)
    parser.add_argument("--fixture", action="store_true", help="Generate an animated cube")
    parser.add_argument("--csv", type=Path, help="New CSV path, also writes PATH.json")
    args = parser.parse_args()
    if not (bool(args.scene) == bool(args.names) == bool(args.frames)):
        parser.error("Supply --scene, --names and --frames together")
    if args.fixture and args.scene:
        parser.error("Choose either --fixture or --scene")
    try:
        if args.csv:
            preflight(args.csv)
        if args.fixture:
            with tempfile.TemporaryDirectory() as folder:
                args.scene = Path(folder) / "Animated cube.blend"
                args.names, args.frames = ["Cube"], [1, 12, 24]
                create_fixture(args.scene)
                run(args)
        else:
            run(args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
