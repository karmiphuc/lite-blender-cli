# Benchmark notes for lite-blender-cli

**Direct Python was our pick for Blender animation.** In a 3,112-object shot, it had the lowest median scene-read time on both machines. For 12 poses in a single call it led on Windows and tied Blender Lab on the Mac mini. A persistent Python worker lets us keep the file open and request exactly the measurements we need.

[Usage](USAGE.md) · [Windows samples](data/windows-samples.csv) · [Mac mini summary](data/mac-summary.csv) · [Replay](data/windows-replay.csv) · [Paired experiments](data/windows-isolation.csv)

We measured CLI startup separately from three earlier experiments covering four routes, two direct implementations and individual optimizations. Each run had a different baseline. Compare within each experiment.

## CLI v0.2.0 · three queries from a shell

Median wall time in **seconds** over four paired rounds, alternating order. Each side returned the same three JSON results. Timings include launching the client, starting Blender, loading the file, executing the queries, collecting stdout and shutting down. [All 12 pairs](data/cli-startup.csv) are included.

| Platform | Input | Three launches | One batch | Time saved |
|---|---|---:|---:|---:|
| Windows x64 | Private R10 | 10.04 s | 3.38 s | 66% |
| Windows x64 | Generated cube | 8.55 s | 2.85 s | 67% |
| Hosted macOS 15 arm64 | Generated cube | 3.70 s | 1.23 s | 67% |

The batch was faster in all 12 pairs. It avoided two startup and shutdown cycles. It still evaluated the requested frames. In the separate warm-process experiment below, grouping requests inside an already open session had little effect on median time.

- **Generated scene.** Run [check_batch.py](check_batch.py) with Blender 5.2.3. It creates a temporary animated cube, then uses the source CLI for a scene read and two three-frame queries. The second includes a repeated frame in reverse order. Both systems passed six integration tests and checked 24 responses against expected values. Windows used Python 3.13.13. [GitHub Actions](https://github.com/karmiphuc/lite-blender-cli/actions/runs/48982101106) used Python 3.13.17 on Apple Silicon. The hosted run is independent of the Mac mini comparison.
- **Private scene.** The installed Windows CLI ran a scene summary followed by the first six and last six frames listed under How we measured. All eight sets matched the recorded scene summary and 48 world-space heights. File hashes matched before and after both workloads. No new private-scene result is available for macOS.

These were fresh processes with ordinary OS caching. We did not flush caches or measure a first-ever install. Four rounds describe these workloads and cannot establish a tail-latency guarantee.

## What won, and where

- **Animation checks.** On Windows, 12 separate pose calls took 43 ms with direct Python, 207 ms with Lab and 224 ms with Rust Blender MCP. Sending one batch narrowed the spread to 41–55 ms.
- **MCP clients.** For a client that requires MCP, Rust Blender MCP opened faster than Lab and responded faster to scene reads on both systems. On the Mac mini, a read fell from 2.83 ms to 0.45 ms. Direct Python took 0.18 ms.
- **Native geometry.** Sculta built 48 boxes in under a millisecond on both systems. It operates on its own geometry. These timings exclude transfer into Blender, rig evaluation and rendering.
- **Rendering.** The two Windows EEVEE passes varied enough that we would not switch tools on that evidence. The Mac run did not complete an isolated render.

## The original comparison

Times are **median / p95 in milliseconds**, lower is faster. Bold marks the lowest Blender median, or the lowest Blender MCP startup time. A dash means the task does not apply. The direct column here uses the original script-based worker.

### Windows · Ryzen 7 9800X3D · Blender 5.2.3 LTS

| Work | Direct bpy | Blender Lab | Rust Blender MCP | Sculta |
|---|---:|---:|---:|---:|
| MCP startup | — | 1311.3 / 1383.1 | **23.7** / 49.1 | 11.9 / 14.6 |
| Scene load | 2959.6 / 3307.8 | **2952.4** / 3206.9 | 3105.3 / 3173.1 | — |
| Scene read | **0.122** / 6.032 | 8.957 / 25.739 | 0.449 / 14.941 | — |
| 48 boxes | **2.642** / 19.243 | 17.362 / 47.634 | 4.095 / 6.237 | 0.594 / 0.734 |
| 12 separate pose calls | **43.0** / 302.6 | 207.3 / 534.2 | 224.4 / 770.8 | — |
| 12 poses in one call | **40.7** / 128.4 | 55.0 / 352.1 | 53.9 / 288.3 | — |
| EEVEE frame | 695.6 / 1362.5 | **569.5** / 1287.6 | 588.2 / 1713.8 | — |

### Mac mini · patched Rust Blender MCP

| Work | Direct bpy | Blender Lab | Patched Rust | Sculta |
|---|---:|---:|---:|---:|
| MCP startup | — | 929 / 1287 | **123** / 128 | 116 / 118 |
| Scene load | **994** / 1011 | 1004 / 1004 | 1004 / 1010 | — |
| Scene read | **0.18** / 0.25 | 2.83 / 3.71 | 0.45 / 0.64 | — |
| 48 boxes | **3.28** / 4.90 | 6.69 / 7.86 | 4.45 / 6.85 | 0.69 / 0.80 |
| 12 separate pose calls | **134** / 141 | 172 / 184 | 270 / 278 | — |
| 12 poses in one call | **127** / 147 | **127** / 133 | 134 / 145 | — |

Mac figures come from the separate Mac mini run's supplied summary. Rust Blender MCP required a private-socket patch. The raw Mac samples, full environment details and patch are unavailable here. Compare routes within a machine. The Mac tie on batched poses favors Lab at p95.

## What we borrowed for direct Python

[Our worker](_lite_blender_worker.py) uses focused requests like Rust Blender MCP's typed queries. The original baseline already kept Blender running. We removed per-request script compilation, resolved object names once per batch and kept the message format small. Requests carry names and frames. No client-provided Python runs in the new worker.

Sculta's fast repeated shapes prompted a second change. Blender now builds a unit mesh once per request and copies it for each remaining box. Each mesh has one user, so editing one box leaves the others independent. This is a Blender implementation of repeated geometry. It makes no assumptions about Sculta's internals.

### Fresh Windows replay · original vs fixed operations

| Work | Samples per route | Original direct | New direct | Median time saved |
|---|---:|---:|---:|---:|
| Scene read | 200 | 0.224 / 0.785 | **0.141** / 0.385 | 37% |
| 1 box | 100 | 0.799 / 2.677 | **0.489** / 0.876 | 39% |
| 48 boxes | 100 | 5.113 / 32.091 | **2.890** / 8.849 | 43% |
| 12 separate pose calls | 40 | 101.217 / 184.565 | **81.547** / 281.286 | 19% |
| 12 poses in one call | 40 | 80.871 / 294.668 | **68.219** / 319.329 | 16% |

The median batched time improved in all four rounds. **Pose p95 got worse**, especially for separate calls. With 40 measurements per route the nearest-rank p95 is the third largest value. We would use batches for throughput and measure again before committing to a latency target.

The replay was a separate Windows run with different baseline timings. Compare only the two columns within that run. We did not measure the new worker rendering. Several changes landed together, so the replay measures their combined effect.

In this replay the original geometry check recorded only X position and vertex and face counts. Its adapter filled in zero Y/Z coordinates and one mesh user by construction. The next experiment reads the actual coordinates, geometry and mesh ownership for **both** variants.

## Which changes helped?

[isolate.py](isolate.py) compares two variants per task inside the same Blender process. It alternates AB and BA, discards two warmup pairs and checks the result outside the clock. The last column counts paired observations in which B took less time. Medians are calculated separately for each column. Times below are milliseconds.

| One change | A median / p95 | B median / p95 | B faster |
|---|---:|---:|---:|
| Compile read script every time → precompile once | 0.01166 / 0.017 | 0.00084 / 0.001 | 50 of 50 |
| Rebuild 48 unit meshes → build one and copy 47 | 2.034 / 2.556 | 1.342 / 1.558 | 50 of 50 |
| Resolve four object names each frame → once per batch | 42.031 / 337.904 | 38.771 / 240.981 | 29 of 40 |
| Send 12 requests → one request for 12 frames | 43.225 / 290.617 | 43.107 / 303.931 | 26 of 40 |

**Mesh reuse was the clearest practical win.** Median time fell 34%. Both variants created 48 named objects and 48 distinct meshes, linked the objects, set their positions and updated the view layer. We checked the actual vertex coordinates, ordered face indices, positions, names, mesh identities and user counts after every build. This result applies to repeated shapes. Unique meshes may behave differently.

**Compilation costs about 11 microseconds here.** In the factory scene we ran the same fixed scene-summary script from source and as a code object, including a fresh namespace in both paths. Each sample averages 100 calls. This isolates compilation overhead inside Blender. The shipped worker calls ordinary functions. The script experiment cannot account for the full read improvement in the replay, which also changed message handling and execution paths.

**Pose work was noisy.** Both lookup variants evaluate the same 12 frames in Blender. Holding object references won most pairs, though the p95 spread makes a precise forecast unreliable. Grouping requests includes client transport, repeated input checks and name resolution. It cuts 12 round trips to one but leaves 12 frame evaluations. The 0.12 ms difference in medians is too small to base a speed claim on. In the original test, batching had a much larger impact on both MCP routes.

The factory-scene experiments run without the production file. The two pose comparisons use R10. Each pair series shares a process and system load, so pair counts are descriptive. The data does not establish a CPU, memory, energy or rendering advantage.

## How we measured

The private R10 scene has 1,260 frames. We checked world-space Z for four objects at frames 308, 338, 344, 346, 524, 733, 760, 896, 990, 1020, 1097 and 1147. All 48 values matched the original Windows reference to five decimal places across eight replay sessions. This checks sampled transforms. It cannot establish visual quality or pixel equality.

- The original Windows test used three rounds in rotating order. The replay used four paired rounds, alternating which worker ran first. Two warmups preceded each repeated workload per round. Timings include local transport and parsing. No language model or interactive viewport was timed.
- Scene reads returned object count and end frame. Scene load includes background Blender startup. MCP startup covers process launch, initialization and tool listing after Blender is ready. Direct uses no MCP.
- Boxes were spaced two units apart. Cleanup and geometry checks were outside the clock. The Blender worker used six threads. The original Windows render test used 1920 × 1080 EEVEE, 11 samples, two passes of frames 524–532 after warming up on 522–523.
- The Windows Lab environment was reconstructed from [Blender Lab](https://projects.blender.org/lab/blender_mcp) 1.0.3 at `2cea8d566d` with Python MCP SDK 1.30.0. The native builds used [Rust Blender MCP](https://github.com/EL4CTEO/rust-blender-mcp/tree/a54655ba1d94d91bd741008cbd6c3bf3ae7f8e13) and [Sculta](https://github.com/wrong-nebula/sculta/tree/f6353e585228243a4159d39fd6b25c35b3bb209e). Lab used its blocking add-on. Rust used guarded execution for the comparable scripts. Different validation and transaction costs are included.
- Run `python results.py` to recompute Windows medians and nearest-rank p95 from the two sample files. Run `python benchmark.py` to exercise the new worker locally. The private production file, original script-execution harness and third-party builds are excluded. [Usage and limitations](USAGE.md) explains testing with your own file.
