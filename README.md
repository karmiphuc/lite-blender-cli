# lite-blender-cli

Inspect a Blender scene and sample animated object heights from the terminal. Get JSON back. Keep Blender running across requests with `batch` or the Python API.

**Three queries, one file load.** On a 3,112-object animation, a scene summary and two sets of height samples took **3.38 seconds** in one Windows CLI session versus **10.04 seconds** across three launches. The saving comes from reusing Blender. We checked all 48 sampled values and the file hash.

**Direct `bpy` won our original animation workflow comparison.** It had the fastest median scene reads and separate pose queries on Windows and a Mac mini. For 12 poses in one batch it led on Windows and tied Blender Lab on the Mac. We refined that design into this tool and tested the CLI on Windows and a [hosted Apple Silicon runner](https://github.com/karmiphuc/lite-blender-cli/actions/runs/48982101106).

[Quick start](#quick-start) · [Python API](USAGE.md) · [Benchmarks and limitations](BENCHMARKS.md) · [Raw data](data)

## Quick start

You need Python 3.10+ and a local Blender installation. We tested Blender 5.2.3 LTS on Windows and macOS arm64. The client uses the Python standard library. Blender supplies `bpy`.

```sh
git clone https://github.com/karmiphuc/lite-blender-cli.git
cd lite-blender-cli
python -m pip install .
```

Use a virtual environment if you want to keep the installation local. With no installation, substitute `python bpy_direct.py` for `lite-blender-cli` from the checkout.

If `blender` is missing from PATH, set `BLENDER_BIN` to the executable. For example, in PowerShell or macOS Terminal, respectively.

```powershell
$env:BLENDER_BIN = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
```

```sh
export BLENDER_BIN=/Applications/Blender.app/Contents/MacOS/Blender
```

Try the built-in factory scene first. No project file is required.

```console
$ lite-blender-cli scene
{"total": 3, "last": 250}
$ lite-blender-cli heights --names Cube --frames 1 12 24
{"names": ["Cube"], "rows": [[1, 0.0], [12, 0.0], [24, 0.0]]}
```

For a trusted shot, replace the example file, object names and frames.

```sh
lite-blender-cli scene shot.blend
lite-blender-cli heights shot.blend --names Root Foot --frames 1 12 24
```

Each row starts with the frame number, followed by world-space Z values in the order requested, rounded to five decimal places. The summary gives the file-wide object count and the active scene's last frame. The CLI prints JSON on success. Errors go to stderr with a nonzero exit code.

### Load once from a shell

Save these two lines as `requests.jsonl` in UTF-8. This example uses the factory scene.

```jsonl
{"op":"scene"}
{"op":"heights","names":["Cube"],"frames":[1,12,24]}
```

On macOS or Linux, run `lite-blender-cli batch < requests.jsonl`. In PowerShell, run `Get-Content requests.jsonl | lite-blender-cli batch`. Add a file after `batch` to use your own scene. The command prints each answer as soon as it is ready. See [batch limits and error handling](USAGE.md#batch-protocol).

## Why direct Python worked well here

We had a specific question for Blender. Where are these four objects on these twelve frames? The client sends that request down a pipe. The worker resolves the objects once, calls `scene.frame_set` for each frame and returns 48 numbers plus frame IDs. There is no tool discovery, socket listener or separate MCP service in that path.

**The expensive mistake is reopening the file.** Each separate CLI invocation pays startup and file load. For repeated checks, use one `batch` stream or Python session. The Windows comparison measured roughly three seconds to load the scene and tens of milliseconds to sample a batch once loaded.

```python
from bpy_direct import Blender

with Blender("shot.blend") as app:
    print(app.scene())
    for frames in ([1, 12, 24], [36, 48, 60]):
        print(app.heights(["Root", "Foot"], frames))
```

### Original comparison · 12 poses

Median elapsed milliseconds, lower is faster. Windows samples include local transport. The Mac mini results are supplied summaries from a separate run using a patched Rust bridge.

| Machine and request pattern | Direct bpy | Blender Lab | Rust Blender MCP |
|---|---:|---:|---:|
| Windows · separate calls | **43.0** | 207.3 | 224.4 |
| Windows · one batch | **40.7** | 55.0 | 53.9 |
| Mac mini · separate calls | **134** | 172 | 270 |
| Mac mini · one batch | **127** | **127** | 134 |

### What we changed

We borrowed the idea of focused queries from Rust Blender MCP and investigated repeated geometry after seeing Sculta's native modeling speed. The new worker accepts fixed operations, skips per-request script compilation, and can copy one template into independent meshes in a scratch session.

In a **separate Windows replay** against our original direct client, median scene reads took 37% less time, 48 boxes took 43% less time and batched pose checks took 16% less time. The slowest pose checks regressed. Batched p95 rose from 295 to 319 ms.

We also [changed one factor at a time](BENCHMARKS.md#which-changes-helped). Copying repeated meshes beat rebuilding them in 50 of 50 pairs. Batching alone barely changed the warm direct median. The combined gains cannot be attributed to a single optimization.

### When to choose something else

- Choose an MCP bridge if your client needs tool discovery or access to an interactive Blender session. Rust Blender MCP started faster and read the scene faster than Lab in these tests.
- Sculta was fastest at native box construction. Its geometry timings exclude transfer into Blender. It did not evaluate the Blender rig.
- This CLI covers scene summaries and object heights. It does not save scenes or render frames. These results say nothing about improved animation quality or EEVEE speed.

## Verify the numbers

```sh
python results.py
python -m unittest -v
python check_batch.py
python benchmark.py --csv scratch.csv
python isolate.py --csv paired.csv
```

The first command needs only Python and the bundled CSV files. The others require Blender. The batch check generates a temporary animated scene and compares three independent launches with one stream. See [usage](USAGE.md) to run tests on your own shot. The production scene is private.

**Trust boundary.** Open trusted files only. The worker uses factory startup, offline mode and disabled automatic script execution. The command protocol accepts no arbitrary code or save requests. The process runs with your user permissions and provides no OS sandbox.
