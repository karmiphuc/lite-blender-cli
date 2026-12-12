"""Recompute the published medians and nearest-rank p95s from sample files."""
from collections import defaultdict
import argparse
import csv
from pathlib import Path
from statistics import median
from bench_data import compare
from math import ceil

DATA = Path(__file__).resolve().parent / "data"


def stats(name):
    values = defaultdict(list)
    with (DATA / name).open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            values[row["Task"], row["Route"]].append(float(row["Milliseconds"]))
    return {key: (median(v), sorted(v)[ceil(len(v)*.95)-1], len(v))
            for key, v in values.items()}


def pair_counts():
    by_task = defaultdict(lambda: defaultdict(dict))
    with (DATA / "windows-isolation.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            values = by_task[row["Task"]][row["Route"]]
            key = row["Round"], row["Sample"]
            if key in values:
                raise ValueError("Duplicate sample")
            values[key] = float(row["Milliseconds"])
    for task, routes in by_task.items():
        a, b = routes
        if routes[a].keys() != routes[b].keys():
            raise ValueError("Unpaired measurements")
        wins = sum(routes[b][i] < t for i, t in routes[a].items())
        yield task, a, b, wins, len(routes[a])


def published():
    launches = defaultdict(list)
    with (DATA / "cli-startup.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            launches[row["Platform"], row["Scene"]].append(
                (float(row["Separate_seconds"]), float(row["Batch_seconds"])))
    for (platform, scene), pairs in launches.items():
        a, b = map(median, zip(*pairs))
        print(f"{platform} {scene} | separate {a:.2f} s, batch {b:.2f} s, "
              f"{1-b/a:.0%} saved, batch faster in {sum(y < x for x, y in pairs)}/{len(pairs)} pairs")
    for f in ("windows-samples.csv", "windows-replay.csv", "windows-isolation.csv"):
        print(f, " | median / p95 in milliseconds")
        for (task, route), (m, p, n) in sorted(stats(f).items()):
            print(f"{task:24} {route:18} {m:11.5f} / {p:11.5f}  n={n}")
    for task, a, b, wins, n in pair_counts():
        print(f"{task} | {b} faster than {a} in {wins}/{n} pairs")
    print("The Mac mini file contains supplied aggregates only.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"),
                        help="Compare two warm CSV runs with their metadata files")
    args = parser.parse_args()
    try:
        if args.compare:
            compare(*args.compare)
        else:
            published()
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
