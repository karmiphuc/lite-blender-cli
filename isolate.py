"""Alternating A/B comparisons. Run with standard Python, not as an add-on."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns


def pairs(task, variants, count, validate, before=lambda: None, repeats=1):
    rows = []
    for i in range(-2, count):
        for route, call in variants[::(-1 if i % 2 else 1)]:
            before()
            start = perf_counter_ns()
            for _ in range(repeats):
                result = call()
            elapsed = (perf_counter_ns() - start) / 1e6 / repeats
            validate(result)
            if i >= 0:
                rows.append((route, task, 1, i + 1, elapsed))
    return rows


def equal(actual, expected):
    if actual != expected:
        raise ValueError("Outputs differ between variants")


def inside_blender(names, frames):
    import bpy

    scene = bpy.context.scene

    if names:
        def sample(reuse):
            objects = [scene.objects[n] for n in names] if reuse else None
            rows = []
            for frame in frames:
                scene.frame_set(frame)
                current = objects if reuse else [scene.objects[n] for n in names]
                rows.append([scene.frame_current] + [
                    round(o.matrix_world.translation.z, 5) for o in current])
            return rows

        expected = sample(False)
        if [row[0] for row in expected] != frames:
            raise ValueError("Unexpected frame sequence")
        return pairs("Pose lookup", [("Per frame", lambda: sample(False)),
                                     ("Per batch", lambda: sample(True))],
                     40, lambda r: equal(r, expected))

    # Only this fixed local literal is compiled. No string from a client or file.
    source = "import bpy\nresult={'total':len(bpy.data.objects),'last':bpy.context.scene.frame_end}"
    code = compile(source, "<baseline>", "exec")

    def run(script):
        namespace = {}
        exec(script, namespace)
        return namespace["result"]

    expected = run(code)
    rows = pairs("Compile cost", [("Source", lambda: run(source)),
                                  ("Precompiled", lambda: run(code))],
                 50, lambda r: equal(r, expected), repeats=100)

    vertices = [(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
             (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]

    def create(copy):
        parts = []
        for i in range(48):
            name = f"tile{i}"
            if copy and i:
                mesh = parts[0].data.copy()
            else:
                mesh = bpy.data.meshes.new(name)
                mesh.from_pydata(vertices, [], faces)
            mesh.name = name
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.collection.objects.link(obj)
            obj.location = (2*i, 0, 0)
            parts.append(obj)
        bpy.context.view_layer.update()
        return parts

    def verify_and_remove(parts):
        equal(len(parts), 48)
        equal(len({obj.data.as_pointer() for obj in parts}), 48)
        for i, obj in enumerate(parts):
            mesh = obj.data
            equal((obj.name, tuple(obj.location), mesh.users), (f"tile{i}", (2*i, 0, 0), 1))
            equal([tuple(v.co) for v in mesh.vertices], vertices)
            equal([tuple(p.vertices) for p in mesh.polygons], faces)
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(mesh)

    rows += pairs("48 meshes", [("Rebuild", lambda: create(False)),
                                ("Copy", lambda: create(True))],
                  50, verify_and_remove, bpy.context.view_layer.update)
    return rows


def launch(scene=None, names=None, frames=None):
    command = [os.getenv("BLENDER_BIN") or "blender", "-b", "--factory-startup",
               "--disable-autoexec", "--offline-mode", "-t", "6", "--python-exit-code", "1"]
    if scene:
        command.append(Path(scene).resolve(strict=True))
    command += ["-P", Path(__file__).resolve(), "--", "isolate-local", json.dumps([names, frames])]
    process = subprocess.run(command, stdout=subprocess.PIPE, timeout=300)
    if process.returncode:
        raise RuntimeError(process.stdout.decode(errors="replace")[-1500:])
    for line in process.stdout.splitlines():
        if line.startswith(b"PAIRS "):
            return json.loads(line[6:])
    raise RuntimeError("No Blender measurements")


def main():
    from bpy_direct import Blender
    from benchmark import summarize

    parser = argparse.ArgumentParser()
    parser.add_argument("--scene")
    parser.add_argument("--names", nargs="+")
    parser.add_argument("--frames", nargs="+", type=int)
    parser.add_argument("--csv", required=True)
    args = parser.parse_args()
    if not (bool(args.scene) == bool(args.names) == bool(args.frames)):
        parser.error("Supply --scene, --names and --frames together")
    output_path = Path(args.csv)
    if output_path.exists() or output_path.is_symlink():
        parser.error(f"Refusing to overwrite {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = launch()
    if args.scene:
        names, frames = args.names, args.frames
        with Blender(args.scene) as client:
            expected = client.heights(names, frames)
            variants = [
                ("Separate", lambda: [client.heights(names, [f])[0] for f in frames]),
                ("Batch", lambda: client.heights(names, frames)),
            ]
            rows += pairs("Request grouping", variants, 40, lambda r: equal(r, expected))
        rows += launch(args.scene, names, frames)
    with open(args.csv, "x", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["Route", "Task", "Round", "Sample", "Milliseconds"])
        writer.writerows(rows)
    grouped = {}
    for route, task, _, _, value in rows:
        grouped.setdefault(f"{task} / {route}", []).append(value)
    summarize(grouped)


if __name__ == "__main__":
    if sys.argv[-2:-1] == ["isolate-local"] and "bpy" in sys.modules:
        print("PAIRS " + json.dumps(inside_blender(*json.loads(sys.argv[-1]))), flush=True)
    else:
        main()
