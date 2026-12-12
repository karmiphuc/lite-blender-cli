# Contributing to lite-blender-cli

A short reproduction, a surprising timing result or a fix to a confusing example all help. You can [open an issue](https://github.com/karmiphuc/lite-blender-cli/issues/new/choose) without writing a patch. Follow our [community guidelines](CODE_OF_CONDUCT.md). Use [private reporting](SECURITY.md) for security issues.

## What makes a useful report?

- Start with the smallest example. Try the factory scene or `python benchmark.py --fixture` before sharing a custom case.
- Include the command, expected result, actual result and relevant versions. Redact paths, identifiers and other private information.
- For performance reports, include the platform, CPU, Blender and Python versions, revision, sample counts, median and p95 when available. Say whether Blender startup was timed. Slower results and failed experiments are welcome.

## Develop locally

Fork the repo and use a branch for your change. From your checkout, Python 3.10 or newer can run the benchmark checks without Blender.

```sh
python -m unittest -v test_benchmark
python results.py
```

For CLI changes, [point the client at Blender](USAGE.md#finding-blender) and run the integration suite.

```sh
python -m unittest -v
python check_batch.py
```

The standalone suite skips file inspection unless `BPY_TEST_SCENE` points to a trusted local file. The batch check generates a temporary scene, exercises the file test and verifies responses and file integrity. If you change packaging, install with `python -m pip install .` in a disposable virtual environment. Run `lite-blender-cli scene` from outside the checkout.

## Benchmark changes

1. Establish a baseline on the parent revision with `python benchmark.py --fixture --csv runs/before.csv`.
2. Change one thing. Repeat with `runs/after.csv` and the same machine, executable and workload.
3. Run `python results.py --compare runs/before.csv runs/after.csv`. Include regressions and explain what the clock covers. Repeat small differences to estimate noise.
4. If you change timing boundaries, sample counts or output semantics, update the protocol in `bench_data.py`, its tests and the methodology. Start a new baseline. Preserve published data under `data/` and document corrections.

## Send a pull request

Keep each change focused. Add a regression test for a bug, update examples when the interface changes, and mention any checks you could not run. Keep the installed client free of third-party runtime dependencies. Please leave out local runs, binary assets, generated environments and private scenes.

CI tests the client package and benchmark contract on two Python versions and runs Blender on Linux. The manual Apple Silicon workflow is available for platform checks. CI verifies behavior and data integrity without a wall-clock speed threshold.
