"""Verify output and compare three CLI launches against a single batch."""
import hashlib
import json
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
import tempfile
import time

FIXTURE = """
import bpy, sys
cube = bpy.data.objects['Cube']
for f, z in [(1, -2), (12, 4), (24, 1)]:
    cube.location.z = z
    cube.keyframe_insert(data_path='location', frame=f)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""


def create_fixture(scene):
    command = [os.getenv("BLENDER_BIN") or "blender", "-b", "--factory-startup",
               "--disable-autoexec", "--offline-mode", "--python-exit-code", "1",
               "--python-expr", FIXTURE, "--", scene]
    subprocess.run(command, check=True, timeout=120, stdout=subprocess.DEVNULL)


def run(scene):
    reference = hashlib.sha256(scene.read_bytes()).digest()
    cli = [sys.executable, Path(__file__).with_name("bpy_direct.py").resolve()]
    expected = [
        {"total": 3, "last": 250},
        {"names": ["Cube"], "rows": [[1, -2], [12, 4], [24, 1]]},
        {"names": ["Cube"], "rows": [[24, 1], [1, -2], [24, 1]]},
    ]
    groups = [[1, 12, 24], [24, 1, 24]]
    requests = [{"op": "scene"}] + [
        {"op": "heights", "names": ["Cube"], "frames": frames} for frames in groups]
    payload = b"".join(json.dumps(r).encode() + b"\n" for r in requests)

    def separate():
        outputs = [subprocess.check_output(cli + ["scene", scene], timeout=150)]
        for frames in groups:
            args = ["heights", scene, "--names", "Cube", "--frames", *map(str, frames)]
            outputs.append(subprocess.check_output(cli + args, timeout=150))
        return outputs

    def batch():
        return subprocess.check_output(cli + ["batch", scene], input=payload,
                                       timeout=150).splitlines()

    times = {"separate": [], "batch": []}
    for trial in range(4):
        for fn in ((separate, batch) if trial % 2 == 0 else (batch, separate)):
            start = time.perf_counter()
            result = fn()
            elapsed = time.perf_counter() - start
            if [json.loads(line) for line in result] != expected:
                raise ValueError(f"Unexpected output from {fn.__name__}")
            times[fn.__name__].append(elapsed)
            print(f"Round {trial+1} {fn.__name__} {elapsed:.4f} s", flush=True)
    if hashlib.sha256(scene.read_bytes()).digest() != reference:
        raise ValueError("File changed")
    print("All 24 responses matched. File unchanged.")
    for label, values in times.items():
        print(f"{label} median {median(values):.4f} s")


if __name__ == "__main__":
    print(platform.system(), platform.machine(), platform.python_version(), flush=True)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "Animated cube.blend"
        create_fixture(path)
        os.environ["BPY_TEST_SCENE"] = str(path)
        subprocess.run([sys.executable, "-m", "unittest", "-v", "test_direct"],
                       cwd=Path(__file__).resolve().parent, check=True, timeout=300)
        run(path)
