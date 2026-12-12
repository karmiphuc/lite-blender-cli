"""Benchmark contract tests. These run without a Blender installation."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import bench_data as data
from results import pair_counts, stats


class WarmRuns(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.before = Path(folder.name) / "before.csv"
        self.after = Path(folder.name) / "after.csv"
        self.rows = [(task, n, i, 2.0) for task, count in data.SCRATCH.items()
                     for n in range(1, data.ROUNDS + 1) for i in range(1, count + 1)]
        self.write(self.before, self.rows)

    def write(self, path, rows):
        data.save(path, rows, "5.2.3", "scratch", ["private/file.blend", "Name"], None)

    def test_summary(self):
        self.assertEqual(data.summary(range(1, 21)), (10.5, 19))
        self.assertEqual(data.summary([7]), (7, 7))

    def test_valid_comparison(self):
        self.write(self.after, [(*r[:3], 1.0) for r in self.rows])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            data.compare(self.before, self.after)
        self.assertEqual(output.getvalue().count("-50.0%"), 4)
        self.assertNotIn("private/file.blend", data.sidecar(self.before).read_text())

    def test_mismatched_run(self):
        self.write(self.after, self.rows)
        path = data.sidecar(self.after)
        meta = json.loads(path.read_text())
        for key in ("inputs", "outputs", "threads", "python", "machine", "system", "blender"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                path.write_text(json.dumps({**meta, key: "different"}))
                data.compare(self.before, self.after)

    def test_changed_file(self):
        self.before.write_bytes(self.before.read_bytes()[:-10])
        with self.assertRaisesRegex(ValueError, "checksum"):
            data.load(self.before)

    def test_bad_samples(self):
        cases = [self.rows[:-1], self.rows + self.rows[:1]]
        for x in (0, -1, float("nan"), float("inf")):
            cases.append([(*self.rows[0][:3], x)] + self.rows[1:])
        for i, rows in enumerate(cases):
            path = self.before.with_name(f"bad-{i}.csv")
            self.write(path, rows)
            with self.subTest(i=i), self.assertRaises(ValueError):
                data.load(path)

    def test_overwrite_protection(self):
        data.sidecar(self.after).touch()
        for path in (self.before, self.after):
            with self.assertRaises(FileExistsError):
                data.preflight(path)


class PublishedData(unittest.TestCase):
    def test_reference_samples(self):
        for file, count in (("windows-samples.csv", 1698), ("windows-replay.csv", 960),
                            ("windows-isolation.csv", 360)):
            self.assertEqual(sum(row[2] for row in stats(file).values()), count)
        self.assertEqual({key: (wins, n) for key, _, _, wins, n in pair_counts()}, {
            "Compile cost": (50, 50), "48 meshes": (50, 50),
            "Request grouping": (26, 40), "Pose lookup": (29, 40)})


if __name__ == "__main__":
    unittest.main()
