# Using lite-blender-cli

See the [quick start](README.md#quick-start) for the CLI. The examples below use the repository checkout. Each CLI invocation starts one Blender process. Use the batch command or Python context manager for multiple queries.

## Finding Blender

If `blender --version` works, the client will use that executable. Otherwise set `BLENDER_BIN` in the same terminal. Adjust these examples to your installation.

Windows PowerShell

```powershell
$env:BLENDER_BIN = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
```

macOS

```sh
export BLENDER_BIN=/Applications/Blender.app/Contents/MacOS/Blender
```

Linux

```sh
export BLENDER_BIN=/opt/blender/blender
```

Test the path with `python bpy_direct.py scene`. Replace `lite-blender-cli` with `python bpy_direct.py` in the examples if you use the checkout directly.

## Tracking motion

`positions` samples object origins as XYZ in world space. Add `--relative-to` to express each point in the reference object's coordinate system at the same frame. This accounts for its translation, rotation and scale, even when the sampled object has a different parent.

```sh
python bpy_direct.py positions --names Cube --relative-to Cube --frames 1 12
```

The factory cube is at its own origin on both frames.

```json
{"names": ["Cube"], "relative_to": "Cube", "rows": [[1, [0.0, 0.0, 0.0]], [12, [0.0, 0.0, 0.0]]]}
```

Each row starts with the frame number, followed by one XYZ triple per requested object in order, rounded to five decimals. The response has `"relative_to": null` for world space. Supply a nonempty reference name from the active scene. If its transform cannot be inverted, for example due to zero scale, the request fails with the object name and frame.

The Python method returns just the rows. Use a marker away from a pivot to track rotation. To check foot contact or prop clearance, inspect the actual geometry in Blender. See [shot checks](skills/blender-mech-scenes/references/shot-checks.md) for an example with a moving torso and planted supports.

```python
from bpy_direct import Blender

with Blender("shot.blend") as app:
    print(app.positions(["Wrist"], range(25, 62), relative_to="Hull"))
    print(app.positions(["LeftHeel", "RightHeel"], range(130, 161)))
```

## Checking a landing

Run [check_landing.py](check_landing.py) from the checkout. It uses one read-only `positions` query. Put a marker on the sprung body and one each on the heel and toe. Choose a span when both should stay loaded. Check the heel separately if the toe lands later.

```sh
python check_landing.py shot.blend --body Hull --supports Heel Toe --contact 130 --end 160
```

This samples every integer frame from contact through end, inclusive. Use 2 to 2,048 frames and up to 63 supports. By default Z is world up. For a moving surface add `--relative-to Deck` and use a reference with its local Z perpendicular to the surface. The coordinates then use the deck's units. Changing scale on the reference changes the measurements.

The JSON report gives each marker its own entry under `supports`. All distances use the chosen coordinate system. Ties at the reported five-decimal precision go to the earliest frame.

| Fields | Meaning |
|---|---|
| `peak_xy_drift`, `drift_frame` | Largest planar displacement from the contact position and its first frame. A slip that returns to the start still registers. |
| `min_dz`, `max_dz` | Lowest and highest vertical offsets from the marker's contact height. A sinking surface can give a negative minimum with zero planar drift. |
| `gap_closed`, `minimum_gap_frame` | Decrease from the initial body Z minus marker Z to its minimum, and the first frame of that minimum. Moving both down together leaves the gap unchanged. |
| `gap_recovered` | Rise in that gap from the minimum to the last frame. This includes any overshoot. |

Use the reported frames to inspect the pose. A tilting body can change the gap, and a pivot can move a toe without the heel slipping. The script reports measurements, leaving tolerances to the shot. See the [worked example](skills/blender-mech-scenes/references/impact-review.md#read-the-landing).

## Batch protocol

`lite-blender-cli batch [file.blend]` reads UTF-8 JSON Lines from stdin and writes one JSON document per line, in order. It keeps a single file open until EOF or the first error. The accepted operations are `scene`, `heights` and `positions`. Only `positions` accepts the optional `relative_to` field. Omit it or use `null` for world space.

```jsonl
{"op":"scene"}
{"op":"heights","names":["Root","Foot"],"frames":[12,1,12]}
{"op":"positions","names":["Wrist"],"frames":[25,60,61],"relative_to":"Hull"}
```

Save the requests as `requests.jsonl`. In a POSIX shell, use `lite-blender-cli batch shot.blend < requests.jsonl`. In PowerShell, use `Get-Content -Encoding utf8 requests.jsonl | lite-blender-cli batch shot.blend`. Change the names and frames to match your shot.

Use 1–64 names and 1–2,048 integer frames in the scene's range. Order and duplicates are preserved. Both the input line excluding its line ending and the normalized worker request must fit in 65,536 bytes. The client escapes non-ASCII characters when forwarding requests.

An invalid request exits with code 2 and reports its line number on stderr. Earlier replies remain valid. The client never retries or skips a failed line. No scratch edits, file changes or script execution can be requested over stdin. The API serializes requests within a session. Close the session after all callers have finished.

Run `python check_batch.py` to test a generated animated cube and time complete CLI invocations. It alternates launch order over four rounds, validates every answer and verifies the file hash after the run. These measurements include process startup, file loading and shutdown. The timings in `benchmark.py` cover work in an already running process.

## Running the benchmarks

Use Python 3.10+ on the client and a local Blender executable. The worker uses Blender's bundled Python. Windows and hosted macOS testing used Blender 5.2.3 LTS.

Set `BLENDER_BIN` to the executable if `blender` is absent from PATH. Run these commands from the unpacked directory.

```sh
python -m unittest -v
python benchmark.py --csv runs/scratch.csv
python isolate.py --csv runs/paired.csv
python results.py
```

The default benchmark creates independent boxes in three fresh factory sessions. The optional scene test uses your own trusted file. Replace the names and frames with ones present in your file.

```sh
python benchmark.py --scene example.blend --names Root Foot --frames 1 12 24 --csv runs/local.csv
python isolate.py --scene example.blend --names Root Foot --frames 1 12 24 --csv runs/paired-local.csv
```

To include the file inspection test in the unit suite, set `BPY_TEST_SCENE` to your file path. CSV creation fails if the target already exists. The timings include message transport and parsing. Cleanup happens outside the timer. Scene load is excluded.

### Comparing warm runs

Use `--fixture` for a generated animated cube with three known world-space heights. Every round checks the file summary and expected values. A custom scene uses its first round as a reference, which verifies consistency rather than artistic correctness.

```sh
python benchmark.py --fixture --csv runs/a.csv
python benchmark.py --fixture --csv runs/b.csv
python results.py --compare runs/a.csv runs/b.csv
```

Each round includes two warmups per task. Three rounds produce 75 samples per box workload, plus 150 scene reads and 30 samples per pose workload when using a file. The report uses nearest-rank p95. Negative changes indicate shorter times. Repeat under comparable load and check both median and p95.

Only `benchmark.py` creates the CSV and JSON pair that `--compare` consumes. Preserve the original CSV bytes. Opening and resaving in a spreadsheet can invalidate the checksum. The JSON records the measurement protocol, operating system family, architecture, Python and Blender versions, thread count, code hashes and input/output fingerprints. It omits local paths, object names, coordinates and hostnames. Code hashes can differ across revisions. For an intentional change in workload or runtime, collect a fresh baseline.

The tool cannot verify identical hardware, system load or external files referenced by a scene. Keep them fixed yourself. Record the commit and relevant hardware in your notes. Run folders under `runs/` are ignored by Git. Review any data you share.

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
