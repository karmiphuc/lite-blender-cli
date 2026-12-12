# Security policy

Please [report a vulnerability privately](https://github.com/karmiphuc/lite-blender-cli/security/advisories/new). Avoid disclosing sensitive details in a public issue or pull request.

Include the affected version or commit, operating system, Blender and Python versions, impact, and the smallest safe reproduction you can share. Remove credentials, personal file paths and proprietary scene content. Please coordinate disclosure through the private report.

## Scope

Security fixes target the current `main` branch. If you see an issue on an earlier revision, include the revision even if you cannot reproduce it on main.

The CLI runs a local Blender process under your account. Use a trusted executable, worker checkout and scene files. Offline mode, factory settings and disabled script auto-execution do not sandbox Blender. The worker inherits your process environment and filesystem permissions.

Batch mode accepts only scene, height and position requests. The scratch API creates temporary geometry. The fixture tests save a generated file in a temporary directory. Benchmark scripts run local code, including a fixed compilation experiment. Keep untrusted files and requests away from this process.

For public bug reports, prefer the built-in factory scene. Inspect logs, timing files and screenshots before sharing them.
