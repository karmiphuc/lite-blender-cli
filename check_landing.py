"""Measure a loaded interval using the existing read-only positions query."""
import argparse
import json
import math

from bpy_direct import Blender


def measure(rows, column):
    """Column 1 is the body. Each following column is a support marker."""
    start = rows[0][column]
    # Resolve ties at the same precision as the reported measurements.
    drift = [round(math.dist(row[column][:2], start[:2]), 5) for row in rows]
    vertical = [row[column][2] - start[2] for row in rows]
    gap = [round(row[1][2] - row[column][2], 5) for row in rows]
    peak = drift.index(max(drift))
    low = gap.index(min(gap))
    return {
        "peak_xy_drift": drift[peak],
        "drift_frame": rows[peak][0],
        "min_dz": round(min(vertical), 5),
        "max_dz": round(max(vertical), 5),
        "gap_closed": round(gap[0] - gap[low], 5),
        "minimum_gap_frame": rows[low][0],
        "gap_recovered": round(gap[-1] - gap[low], 5),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="Trusted .blend file")
    parser.add_argument("--body", required=True, help="Marker on the upper mass")
    parser.add_argument("--supports", nargs="+", required=True, help="Loaded markers")
    parser.add_argument("--contact", type=int, required=True, help="First loaded frame")
    parser.add_argument("--end", type=int, required=True, help="Last loaded frame, inclusive")
    parser.add_argument("--relative-to", help="Moving surface with local Z pointing up")
    args = parser.parse_args()
    names = [args.body, *args.supports]
    if len(names) > 64 or len(set(names)) != len(names) or args.relative_to in names:
        parser.error("Use a distinct body, reference and up to 63 distinct supports")
    if not 1 <= args.end - args.contact < 2048:
        parser.error("Expected a loaded interval of 2 to 2048 frames")

    try:
        with Blender(args.file) as app:
            rows = app.positions(names, range(args.contact, args.end + 1),
                                 relative_to=args.relative_to)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))

    print(json.dumps({
        "body": args.body, "relative_to": args.relative_to,
        "contact": args.contact, "end": args.end,
        "supports": {name: measure(rows, i) for i, name in enumerate(args.supports, 2)},
    }, allow_nan=False))


if __name__ == "__main__":
    main()
