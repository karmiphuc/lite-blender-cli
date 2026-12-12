# Using lite-blender-cli

See the [quick start](README.md#quick-start) for the CLI. The examples below use the repository checkout. Each CLI invocation starts one Blender process. Use the batch command or Python context manager for multiple queries.

## Batch protocol

`lite-blender-cli batch [file.blend]` reads UTF-8 JSON Lines from stdin and writes one JSON document per line, in order. It keeps a single file open until EOF or the first error. Only two request shapes are accepted.

```jsonl
{"op":"scene"}
{"op":"heights","names":["Root","Foot"],"frames":[12,1,12]}
```

Use 1–64 names and 1–2,048 integer frames in the scene's range. Order and duplicates are preserved. Both the input line excluding its line ending and the normalized worker request must fit in 65,536 bytes. The client escapes non-ASCII characters when forwarding requests.

An invalid request exits with code 2 and reports its line number on stderr. Earlier replies remain valid. The client never retries or skips a failed line. No scratch edits, file changes or script execution can be requested over stdin. The API serializes requests within a session. Close the session after all callers have finished.

Run `python check_batch.py` to test a generated animated cube and time complete CLI invocations. It alternates launch order over four rounds, validates every answer and verifies the file hash after the run. These measurements include process startup, file loading and shutdown. The timings in `benchmark.py` cover work in an already running process.

## Running the benchmarks

Use Python 3.10+ on the client and a local Blender executable. The worker uses Blender's bundled Python. Windows and hosted macOS testing used Blender 5.2.3 LTS.

Set `BLENDER_BIN` to the executable if `blender` is absent from PATH. Run these commands from the unpacked directory.

```sh
python -m unittest -v
python benchmark.py --csv scratch.csv
python isolate.py --csv paired.csv
python results.py
```

The default benchmark creates independent boxes in three fresh factory sessions. The optional scene test uses your own trusted file. Replace the names and frames with ones present in your file.

```sh
python benchmark.py --scene example.blend --names Root Foot --frames 1 12 24 --csv local.csv
python isolate.py --scene example.blend --names Root Foot --frames 1 12 24 --csv paired-local.csv
```

To include the file inspection test in the unit suite, set `BPY_TEST_SCENE` to your file path. CSV creation fails if the target already exists. The timings include message transport and parsing. Cleanup happens outside the timer. Scene load is excluded.

## Using the client

```python
from bpy_direct import Blender

with Blender("example.blend") as app:
    print(app.version, app.scene())
    print(app.heights(["Root", "Foot"], [1, 12, 24]))
```

Each row starts with a frame number, then one world-space Z value per object in the requested order, rounded to five decimals. The worker evaluates each requested frame and stays on the last frame until the next request or exit. The scene summary reports the file-wide object count and the active scene's end frame. Use objects from the active scene. Send one request at a time per worker.

```python
with Blender() as scratch:
    print(scratch.boxes(48))
    print(scratch.inspect_boxes()[-1])
    scratch.clear_boxes()
```

Scratch mode creates the first unit mesh from vertices and faces, then copies its mesh data for each remaining box. All boxes are independently editable in Blender. This operation is a benchmark primitive. It does not save or export objects.

## Scope and safeguards

The controller starts a background Blender child with factory startup, automatic script execution disabled and offline mode. It uses stdin and stdout. No server, listening port, add-on installation, generic Python execution request or save operation is needed. A loaded file disables scratch operations. Use trusted input files only. A normal child process inherits user permissions and environment variables. This design provides no OS sandbox.

The public benchmark exercises the new worker. The historical comparisons used separate clients and a private scene. Recomputing the CSV statistics is distinct from reproducing those workloads on another machine. The separate isolation experiment runs a fixed local script literal to time compilation. Its script input is hardcoded. The installed CLI excludes this experiment.
