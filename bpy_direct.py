"""A single Blender process for sequential queries. Requires only Python 3.10+."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading

PREFIX = b"BPY_DIRECT "


class Blender:
    """Use as a context manager. One caller at a time."""

    def __init__(self, scene=None, *, executable=None, threads=6, timeout=120):
        self.timeout = timeout
        self.replies = queue.Queue()
        self.scratch = scene is None
        command = [executable or os.getenv("BLENDER_BIN") or "blender", "-b",
                   "--factory-startup", "--disable-autoexec", "--offline-mode",
                   "-t", str(threads), "--python-exit-code", "1"]
        if scene is not None:
            path = Path(scene).resolve(strict=True)
            if not path.is_file() or path.suffix.lower() != ".blend":
                raise ValueError("Expected a .blend file")
            command.append(path)
        command += ["-P", Path(__file__).with_name("_lite_blender_worker.py").resolve(),
                    "--", "scratch" if self.scratch else "inspect"]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE)
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.version = self._receive()["version"]
        except BaseException:
            self.close()
            raise

    def _read(self):
        try:
            for line in self.process.stdout:
                if line.startswith(PREFIX):
                    self.replies.put(line[len(PREFIX):])
        finally:
            self.replies.put(None)

    def _receive(self):
        try:
            line = self.replies.get(timeout=self.timeout)
        except queue.Empty as exc:
            self.close()
            raise TimeoutError("Blender did not respond") from exc
        if line is None:
            raise RuntimeError("Blender exited before replying. Check stderr.")
        reply = json.loads(line)
        if "error" in reply:
            raise ValueError(reply["error"])
        return reply["result"]

    def _call(self, op, **fields):
        data = json.dumps(dict(op=op, **fields), separators=(",", ":")).encode()
        if len(data) > 65536:
            raise ValueError("Request too large")
        self.process.stdin.write(data + b"\n")
        self.process.stdin.flush()
        return self._receive()

    def scene(self):
        return self._call("scene")

    def heights(self, names, frames):
        """World-space Z in input order. Leaves this process at the last frame."""
        return self._call("heights", names=list(names), frames=list(frames))

    def boxes(self, count):
        """Create one row of independent unit meshes in a scratch session."""
        return self._call("boxes", count=count)

    def inspect_boxes(self):
        return self._call("inspect_boxes")

    def clear_boxes(self):
        return self._call("clear_boxes")

    def close(self):
        try:
            self.process.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def main():
    import argparse

    parser = argparse.ArgumentParser(
        prog="lite-blender-cli", description="Inspect a trusted Blender file as JSON.")
    commands = parser.add_subparsers(dest="command", required=True)
    for command, description in [
        ("scene", "Report object count and last frame"),
        ("heights", "Sample object world-space Z across frames"),
    ]:
        sub = commands.add_parser(command, help=description)
        sub.add_argument("file", nargs="?", help="A .blend file (default: factory scene)")
        if command == "heights":
            sub.add_argument("--names", nargs="+", required=True)
            sub.add_argument("--frames", nargs="+", type=int, required=True)
    args = parser.parse_args()
    try:
        with Blender(args.file) as app:
            if args.command == "scene":
                result = app.scene()
            else:
                result = {"names": args.names, "rows": app.heights(args.names, args.frames)}
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
