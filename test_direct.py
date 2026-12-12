"""Integration tests. Pass a trusted file as BPY_TEST_SCENE for inspection checks."""
import json
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest

from bpy_direct import Blender, run_batch


class Integration(unittest.TestCase):
    def test_batch(self):
        requests = [
            {"op": "scene"},
            {"op": "heights", "names": ["Cube"], "frames": [2, 1, 2]},
            {"op": "boxes", "count": 1},
            {"op": "scene"},
        ]
        command = [sys.executable, str(Path(__file__).with_name("bpy_direct.py")), "batch"]
        proc = subprocess.run(command, input="\n".join(map(json.dumps, requests)),
                              text=True, capture_output=True, timeout=150)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("Line 3", proc.stderr)
        self.assertEqual([json.loads(x) for x in proc.stdout.splitlines()],
                         [{"total": 3, "last": 250},
                          {"names": ["Cube"], "rows": [[2, 0], [1, 0], [2, 0]]}])

    def test_invalid_batch_input(self):
        for data in [b'{', b'[]', b'\xff', b'{"op":"exec"}', b'{"op":"scene","x":1}',
                     b'{"op":"heights","names":"Cube","frames":[1]}',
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
        bad = subprocess.run(command + ["scene", "missing.txt"],
                             capture_output=True, timeout=10)
        self.assertEqual(bad.returncode, 2)
        self.assertFalse(bad.stdout)
        self.assertIn(b"error:", bad.stderr)

    def test_scratch(self):
        with Blender() as app:
            initial = app.scene()
            with self.assertRaises(ValueError):
                app.heights("Cube", [1])
            for op, params in [
                ("exec", {"code": "1+1"}), ("save", {}), ("scene", {"extra": 1}),
                ("boxes", {"count": True}), ("boxes", {"count": 4097}),
                ("heights", {"names": ["missing"], "frames": [1]}),
                ("heights", {"names": ["Cube"], "frames": [0]}),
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
