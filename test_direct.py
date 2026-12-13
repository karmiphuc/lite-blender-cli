"""Integration tests. Pass a trusted file as BPY_TEST_SCENE for inspection checks."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from bpy_direct import Blender, run_batch
from check_landing import measure


MOVING_FRAME = """
import bpy, math, sys
hull = bpy.data.objects.new("Hull", None)
bpy.context.scene.collection.objects.link(hull)
cube = bpy.data.objects["Cube"]
cube.parent = hull
for frame in (1, 12, 13, 14):
    if frame == 12:
        hull.location = (10, -3, 4)
        hull.rotation_euler.z = math.pi / 2
        hull.scale = (2, 3, 1)
    if frame == 14:
        hull.scale.x = 0
    for prop in ("location", "rotation_euler", "scale"):
        hull.keyframe_insert(data_path=prop, frame=frame)
    cube.location = (1 if frame < 13 else 1.5, 2, 3)
    cube.keyframe_insert(data_path="location", frame=frame)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""


LANDING = """
import bpy, math, sys

def marker(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj

deck = marker("Deck")
hull = marker("Hull", deck)
heel = marker("Heel", deck)
toe = marker("Toe", deck)
for i, (surface, gap) in enumerate([(0, 4), (-.5, 4), (-1, 2), (-1, 2.5)]):
    deck.location.x = i
    deck.rotation_euler.z = math.pi / 2 * i
    deck.keyframe_insert(data_path="rotation_euler", frame=130+i)
    hull.location.z = surface + gap
    heel.location = (-1, 0, surface)
    toe.location = (1.03, .04, surface) if i == 1 else (1, 0, surface)
    for obj in (deck, hull, heel, toe):
        obj.keyframe_insert(data_path="location", frame=130+i)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""


def save_fixture(path, script):
    subprocess.run([os.getenv("BLENDER_BIN") or "blender", "-b", "--factory-startup",
                    "--disable-autoexec", "--offline-mode", "--python-exit-code", "1",
                    "--python-expr", script, "--", path],
                   check=True, stdout=subprocess.DEVNULL, timeout=120)


class Integration(unittest.TestCase):
    def test_first_peak_on_equal_excursions(self):
        rows = [[frame, [0, 0, 2], [x, 0, 0]]
                for frame, x in enumerate([1.0, .9, 1.1], 10)]
        result = measure(rows, 2)
        self.assertEqual(result["peak_xy_drift"], .1)
        self.assertEqual(result["drift_frame"], 11)

    def test_landing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Landing test.blend"
            save_fixture(path, LANDING)
            before = hashlib.sha256(path.read_bytes()).digest()
            command = [sys.executable, Path(__file__).with_name("check_landing.py"), path,
                       "--body", "Hull", "--supports", "Heel", "Toe", "--contact", "130"]
            out = subprocess.check_output(command + ["--end", "133", "--relative-to", "Deck"],
                                          timeout=150)
            heel = {"peak_xy_drift": 0, "drift_frame": 130, "min_dz": -1, "max_dz": 0,
                    "gap_closed": 2, "minimum_gap_frame": 132, "gap_recovered": .5}
            toe = dict(heel, peak_xy_drift=.05, drift_frame=131)
            self.assertEqual(json.loads(out), {
                "body": "Hull", "relative_to": "Deck", "contact": 130, "end": 133,
                "supports": {"Heel": heel, "Toe": toe},
            })
            # In world space the whole deck moves, with no gap change on the first step.
            world = json.loads(subprocess.check_output(command + ["--end", "131"], timeout=150))
            self.assertIsNone(world["relative_to"])
            self.assertGreater(world["supports"]["Heel"]["peak_xy_drift"], 1)
            self.assertEqual(world["supports"]["Heel"]["gap_closed"], 0)
            for extra in (["--end", "130"], ["--end", "2178"],
                          ["--end", "133", "--relative-to", "Toe"]):
                bad = subprocess.run(command + extra, capture_output=True, timeout=10)
                self.assertEqual(bad.returncode, 2)
                self.assertFalse(bad.stdout)
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), before)

    def test_batch(self):
        requests = [
            {"op": "scene"},
            {"op": "heights", "names": ["Cube"], "frames": [2, 1, 2]},
            {"op": "positions", "names": ["Cube"], "frames": [2], "relative_to": "Cube"},
            {"op": "boxes", "count": 1},
            {"op": "scene"},
        ]
        command = [sys.executable, str(Path(__file__).with_name("bpy_direct.py")), "batch"]
        proc = subprocess.run(command, input="\n".join(map(json.dumps, requests)),
                              text=True, capture_output=True, timeout=150)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("Line 4", proc.stderr)
        self.assertEqual([json.loads(x) for x in proc.stdout.splitlines()],
                         [{"total": 3, "last": 250},
                          {"names": ["Cube"], "rows": [[2, 0], [1, 0], [2, 0]]},
                          {"names": ["Cube"], "relative_to": "Cube", "rows": [[2, [0, 0, 0]]]}])

    def test_invalid_batch_input(self):
        for data in [b'{', b'[]', b'\xff', b'{"op":"exec"}', b'{"op":"scene","x":1}',
                     b'{"op":"heights","names":"Cube","frames":[1]}',
                     b'{"op":"heights","names":["Cube"],"frames":[1],"relative_to":"Cube"}',
                     b'{"op":"positions","names":["Cube"],"frames":[1],"save":true}',
                     b'{"op":"positions","names":["Cube"],"frames":1}',
                     b'{"op":"scene"}' + b' ' * 65536]:
            with self.subTest(data=data[:30]), self.assertRaisesRegex(ValueError, "Line 1"):
                run_batch(None, io.BytesIO(data), io.StringIO())

    def test_invalid_configuration(self):
        for options in [{"threads": 0}, {"threads": True}, {"timeout": float("nan")},
                        {"timeout": -1}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                Blender(**options)

    def test_cli(self):
        command = [sys.executable, str(Path(__file__).with_name("bpy_direct.py"))]
        result = subprocess.run(command + ["heights", "--names", "Cube",
                                "--frames", "24", "1"], check=True,
                                capture_output=True, timeout=150)
        self.assertEqual(json.loads(result.stdout),
                         {"names": ["Cube"], "rows": [[24, 0], [1, 0]]})
        pos = subprocess.run(command + ["positions", "--names", "Cube", "--frames", "1"],
                             check=True, capture_output=True, timeout=150)
        self.assertEqual(json.loads(pos.stdout),
                         {"names": ["Cube"], "relative_to": None, "rows": [[1, [0, 0, 0]]]})
        bad = subprocess.run(command + ["scene", "missing.txt"],
                             capture_output=True, timeout=10)
        self.assertEqual(bad.returncode, 2)
        self.assertFalse(bad.stdout)
        self.assertIn(b"error:", bad.stderr)

    def test_moving_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Moving frame.blend"
            save_fixture(path, MOVING_FRAME)
            before = hashlib.sha256(path.read_bytes()).digest()
            with Blender(path) as app:
                self.assertEqual(app.positions(["Cube"], [1, 12, 13]),
                                 [[1, [1, 2, 3]], [12, [4, -1, 7]], [13, [4, 0, 7]]])
                # The hull turns before the cube moves, then the cube slides at constant Z.
                self.assertEqual(app.positions(["Cube", "Hull", "Cube"], [12, 1, 13, 12],
                                               relative_to="Hull"),
                                 [[f, [x, 2, 3], [0, 0, 0], [x, 2, 3]]
                                  for f, x in [(12, 1), (1, 1), (13, 1.5), (12, 1)]])
                with self.assertRaisesRegex(ValueError, "Hull.*frame 14"):
                    app.positions(["Cube"], [12, 14], relative_to="Hull")
                self.assertEqual(app.heights(["Cube"], [12, 13]), [[12, 7], [13, 7]])
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), before)

    def test_scratch(self):
        with Blender() as app:
            initial = app.scene()
            with self.assertRaises(ValueError):
                app.heights("Cube", [1])
            with self.assertRaises(ValueError):
                app.positions("Cube", [1])
            for name in ["", "absent", True, ["Cube"]]:
                with self.subTest(reference=name), self.assertRaises(ValueError):
                    app.positions(["Cube"], [1], relative_to=name)
            for op, params in [
                ("exec", {"code": "1+1"}), ("save", {}), ("scene", {"extra": 1}),
                ("boxes", {"count": True}), ("boxes", {"count": 4097}),
                ("heights", {"names": ["missing"], "frames": [1]}),
                ("heights", {"names": ["Cube"], "frames": [0]}),
                ("positions", {"names": ["Cube"], "frames": [True]}),
                ("positions", {"names": ["Cube"] * 65, "frames": [1]}),
                ("positions", {"names": ["Cube"], "frames": [1] * 2049}),
            ]:
                with self.subTest(op=op, params=params), self.assertRaises(ValueError):
                    app._call(op, **params)
            self.assertEqual(app.scene(), initial)
            self.assertEqual(app.heights(["Cube"], [2, 1, 2]),
                             [[2, 0], [1, 0], [2, 0]])
            self.assertEqual(app.boxes(48), {"count": 48, "end": 94})
            with self.assertRaises(ValueError):
                app.boxes(1)
            self.assertEqual(app.inspect_boxes(), [
                [f"tile{i}", [2*i, 0, 0], 8, 6, 1] for i in range(48)])
            self.assertEqual(app.clear_boxes(), 0)
            self.assertEqual(app.scene(), initial)
        self.assertEqual(app.process.returncode, 0)
        app.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            app.scene()

    @unittest.skipUnless(os.getenv("BPY_TEST_SCENE"), "Set BPY_TEST_SCENE")
    def test_inspection(self):
        with Blender(os.environ["BPY_TEST_SCENE"]) as app:
            initial = app.scene()
            for op, params in [("boxes", {"count": 1}), ("clear_boxes", {}),
                               ("exec", {"code": "1+1"}), ("save", {})]:
                with self.subTest(op=op), self.assertRaises(ValueError):
                    app._call(op, **params)
            self.assertEqual(app.scene(), initial)


if __name__ == "__main__":
    unittest.main()
