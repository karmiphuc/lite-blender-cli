"""A single Blender process for sequential queries. Requires only Python 3.10+."""
import json
import math
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

PREFIX = b"BPY_DIRECT "
MAX_REQUEST = 65536


class Blender:
    """Use as a context manager. One caller at a time."""

    def __init__(self, scene=None, *, executable=None, threads=6, timeout=120):
        if type(threads) is not int or not 1 <= threads <= 1024:
            raise ValueError("Expected 1 to 1024 threads")
        if not math.isfinite(timeout) or not 0 < timeout <= threading.TIMEOUT_MAX:
            raise ValueError("Invalid timeout")
        self.timeout = timeout
        self._lock = threading.Lock()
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
            self.process.kill()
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
        if len(data) > MAX_REQUEST:
            raise ValueError("Request too large")
        with self._lock:
            if self.process.stdin.closed or self.process.poll() is not None:
                raise RuntimeError("Blender session is closed")
            self.process.stdin.write(data + b"\n")
            self.process.stdin.flush()
            return self._receive()

    def scene(self):
        return self._call("scene")

    def heights(self, names, frames):
        """World-space Z in input order. Leaves this process at the last frame."""
        if isinstance(names, str):
            raise ValueError("Pass object names as a list, even for one object")
        return self._call("heights", names=list(names), frames=list(frames))

    def positions(self, names, frames, *, relative_to=None):
        """Object origins in world space or a reference object's animated local space."""
        if isinstance(names, str):
            raise ValueError("Pass object names as a list, even for one object")
        return self._call("positions", names=list(names), frames=list(frames),
                          relative_to=relative_to)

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


def sample_result(app, op, names, frames, relative_to=None):
    if op == "heights":
        return {"names": names, "rows": app.heights(names, frames)}
    rows = app.positions(names, frames, relative_to=relative_to)
    return {"names": names, "relative_to": relative_to, "rows": rows}


def run_batch(app, stream, output):
    """Only public inspection operations are available on the CLI."""
    number = 0
    while line := stream.readline(MAX_REQUEST + 2):
        number += 1
        try:
            if len(line.rstrip(b"\r\n")) > MAX_REQUEST:
                raise ValueError("Request too large")
            request = json.loads(line.decode("utf-8"))
            if request == {"op": "scene"}:
                result = app.scene()
            elif (isinstance(request, dict) and request.get("op") in ("heights", "positions")
                  and isinstance(request.get("names"), list)
                  and isinstance(request.get("frames"), list)):
                extra = set(request) - {"op", "names", "frames"}
                if extra and (request["op"] != "positions" or extra != {"relative_to"}):
                    raise ValueError("Unexpected sampling field")
                result = sample_result(app, **request)
            else:
                raise ValueError("Expected a scene, heights or positions request")
            print(json.dumps(result, allow_nan=False, separators=(",", ":")),
                  file=output, flush=True)
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"Line {number}: {exc}") from exc


def main():
    import argparse

    parser = argparse.ArgumentParser(
        prog="lite-blender-cli", description="Inspect a trusted Blender file as JSON.")
    commands = parser.add_subparsers(dest="command", required=True)
    for command, description in [
        ("scene", "Report object count and last frame"),
        ("heights", "Sample object world-space Z across frames"),
        ("positions", "Sample object origins as XYZ across frames"),
        ("batch", "Read inspection requests as JSON Lines from stdin"),
    ]:
        sub = commands.add_parser(command, help=description)
        sub.add_argument("file", nargs="?", help="A .blend file (default: factory scene)")
        if command in ("heights", "positions"):
            sub.add_argument("--names", nargs="+", required=True)
            sub.add_argument("--frames", nargs="+", type=int, required=True)
        if command == "positions":
            sub.add_argument("--relative-to", help="Express XYZ in this object's local space")
    args = parser.parse_args()
    try:
        with Blender(args.file) as app:
            if args.command == "batch":
                run_batch(app, sys.stdin.buffer, sys.stdout)
                return
            if args.command == "scene":
                result = app.scene()
            else:
                result = sample_result(app, args.command, args.names, args.frames,
                                       getattr(args, "relative_to", None))
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
