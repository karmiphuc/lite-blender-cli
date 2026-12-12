"""Run a scratch geometry test and optionally sample a local scene."""
import argparse
import csv
import math
import statistics
import time

from bpy_direct import Blender


def measure(session, names=None, frames=None):
    samples = {}
    expected = None

    def timed(task, fn, expected_result, n, before=None):
        values = []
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
                  {"count": count, "end": 2 * (count - 1)}, 25, session.clear_boxes)
            if session.inspect_boxes() != [
                [f"tile{i}", [i * 2, 0, 0], 8, 6, 1] for i in range(count)
            ]:
                raise ValueError("Invalid geometry or mesh sharing")
            session.clear_boxes()
    else:
        timed("Scene read", session.scene, session.scene(), 50)
        expected = session.heights(names, frames)
        timed("Separate poses", lambda: [
            session.heights(names, [f])[0] for f in frames], expected, 10)
        timed("Batched poses", lambda: session.heights(names, frames), expected, 10)
    return samples, expected


def summarize(samples):
    for label, values in samples.items():
        p95 = sorted(values)[math.ceil(.95 * len(values)) - 1]
        print(f"{label:20} {statistics.median(values):9.3f} / {p95:9.3f} ms "
              f"(n={len(values)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene")
    parser.add_argument("--names", nargs="+")
    parser.add_argument("--frames", nargs="+", type=int)
    parser.add_argument("--csv")
    args = parser.parse_args()
    if not (bool(args.scene) == bool(args.names) == bool(args.frames)):
        parser.error("Supply --scene, --names and --frames together")
    rows = []
    pooled = {}
    reference = None
    for trial in range(1, 4):
        with Blender() as session:
            if trial == 1:
                print("Blender", session.version, " | median / p95")
            samples, _ = measure(session)
        if args.scene:
            with Blender(args.scene) as session:
                poses, heights = measure(session, args.names, args.frames)
                if reference is not None and heights != reference:
                    raise ValueError("Pose mismatch between processes")
                reference = heights
                samples.update(poses)
        for task, times in samples.items():
            pooled.setdefault(task, []).extend(times)
            rows.extend((task, trial, i, t) for i, t in enumerate(times, 1))
    summarize(pooled)
    if args.csv:
        with open(args.csv, "x", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["Task", "Round", "Sample", "Milliseconds"])
            writer.writerows(rows)


if __name__ == "__main__":
    main()
