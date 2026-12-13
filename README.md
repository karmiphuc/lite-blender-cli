# lite-blender-cli

[![CI](https://github.com/karmiphuc/lite-blender-cli/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/karmiphuc/lite-blender-cli/actions/workflows/ci.yml)
[![Apple Silicon](https://github.com/karmiphuc/lite-blender-cli/actions/workflows/macos.yml/badge.svg)](https://github.com/karmiphuc/lite-blender-cli/actions/workflows/macos.yml)
[MIT](LICENSE) · [Usage](USAGE.md) · [Benchmarks](BENCHMARKS.md) · [Contributing](CONTRIBUTING.md)

Inspect Blender files from the terminal, track animated objects in world or local space, and measure how changes affect your workflow. The client uses Python's standard library and talks to a local Blender process over pipes. No add-on or server setup is required.

**Load once for repeated queries.** On a 3,112-object animation, a scene summary and two sets of height samples took a median **3.38 seconds** in one Windows CLI session versus **10.04 seconds** across three launches. All 48 sampled heights matched. [See the four paired rounds and limitations](BENCHMARKS.md#cli-v020--three-queries-from-a-shell).

## Quick start

Use Python 3.10+ and a local Blender executable. We test with Blender 5.2.3 LTS. If your system uses `python3`, substitute that for `python`.

```sh
git clone https://github.com/karmiphuc/lite-blender-cli.git
cd lite-blender-cli
python bpy_direct.py scene
python bpy_direct.py heights --names Cube --frames 1 12 24
```

These commands use Blender's factory scene. The second prints one row per frame, with world-space Z in the order you requested.

```json
{"names": ["Cube"], "rows": [[1, 0.0], [12, 0.0], [24, 0.0]]}
```

If Blender is missing from PATH, [set BLENDER_BIN](USAGE.md#finding-blender). To install the command in your active virtual environment, run `python -m pip install .` from the checkout.

## Inspect your own shot

Use a trusted file and replace the object names with ones from the active scene. The summary gives the file-wide object count and active scene's last frame.

```sh
lite-blender-cli scene shot.blend
lite-blender-cli heights shot.blend --names Root Foot --frames 1 12 24
lite-blender-cli positions shot.blend --names Foot --frames 1 12 24
lite-blender-cli positions shot.blend --names Wrist --relative-to Hull --frames 1 12 24
```

Is a planted foot sliding sideways? Check its world XYZ. Is a wrist reaching while the torso turns? Use the torso as the [reference object](USAGE.md#tracking-motion). A wrist can rise in world space while staying parked against the torso.

For a heavy landing, use the [landing check](USAGE.md#checking-a-landing) in the checkout to measure horizontal drift, vertical travel and the change in height between the body and each foot. The [Blender mech scenes skill](skills/blender-mech-scenes/SKILL.md) covers modeling, staging and [checking the finished shot](skills/blender-mech-scenes/references/impact-review.md).

For multiple requests, use [JSON Lines batch mode](USAGE.md#batch-protocol) or keep a Python session open.

```python
from bpy_direct import Blender

with Blender("shot.blend") as app:
    print(app.scene())
    print(app.heights(["Root", "Foot"], [1, 12, 24]))
```

The worker starts in background mode with factory settings, offline mode and automatic script execution disabled. It accepts fixed operations and has no save command. It runs with your account's permissions. [Read the security policy](SECURITY.md) before processing files from others.

## Run a benchmark

Use the checkout for benchmarks. The installed package contains only the client and worker. You can reproduce a small animation benchmark without downloading any assets.

```sh
python benchmark.py --fixture --csv runs/before.csv
# Change one thing, or repeat unchanged to measure noise.
python benchmark.py --fixture --csv runs/after.csv
python results.py --compare runs/before.csv runs/after.csv
```

The comparison reports median, p95 and sample count per task. Keep each CSV with its `.csv.json` metadata. The tool checks sample completeness, input and output fingerprints, and environment compatibility. Use the same machine and similar load for a meaningful comparison.

| Question | Command |
|---|---|
| How long do complete CLI launches take? | `python check_batch.py` |
| How fast is the worker once Blender is open? | `python benchmark.py --fixture` |
| What does a single optimization change? | `python isolate.py --csv runs/paired.csv` |
| Can I inspect the published measurements without Blender? | `python results.py` |

[Benchmark your own scene](USAGE.md#running-the-benchmarks) · [Browse raw data](data) · [Read the methodology](BENCHMARKS.md)

## Where direct Python helped

Direct `bpy` had the lowest median scene-read and separate pose-query times in our original Windows and Mac mini comparison. For 12 poses in one batch it led on Windows and tied Blender Lab on the Mac. That experiment used an earlier client. We later tested this CLI on Windows and a [hosted Apple Silicon runner](https://github.com/karmiphuc/lite-blender-cli/actions/runs/48982101106).

A focused worker skips tool discovery and per-request script compilation. Holding the file open avoids repeated startup. Once Blender is open, the cost of evaluating frames remains. In our [paired experiments](BENCHMARKS.md#which-changes-helped), batching inside a warm process barely moved the median. The revised worker's batched p95 was worse in one Windows replay.

If you need an interactive MCP client, the Rust bridge had faster startup and scene reads than Lab in our comparison. Sculta excelled at building native geometry. Neither result measures the time to render a finished animation.

## Help improve the bench

[Report a bug, share a benchmark or suggest a change](https://github.com/karmiphuc/lite-blender-cli/issues/new/choose). A result that contradicts ours is especially useful. Tell us which version, workload and machine you used. Keep private scenes and credentials out of public issues.

See [how to contribute](CONTRIBUTING.md), [community expectations](CODE_OF_CONDUCT.md) and [private security reporting](SECURITY.md). Licensed under the [MIT License](LICENSE).
