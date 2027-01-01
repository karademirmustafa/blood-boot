# Reproduce the pinned Blood toolchain

Blood is pre-alpha and makes no compatibility promise before 1.0, so Blood Boot pins one exact release. `tools/toolchain.json` records the version, the commit its tag points to, and the SHA-256 of each supported archive.

You need Python 3.9 or newer, network access to GitHub, and Clang 16 or newer (18 or newer on Linux arm64). Run from the repository root:

```sh
python3 tools/toolchain.py install .blood-toolchain
python3 tools/toolchain.py verify .blood-toolchain/blood
```

`install` checks the archive before extracting it and stops on a mismatch. `verify` copies this probe into two clean directories with separate caches. Each time it runs the test, builds the program and checks its output. It then compares the two binaries and prints one JSON line with `"identical": true`. It checks the version that the compiler reports, not where the compiler came from, so use the one that `install` created.

## Recorded result

| Item | Value |
|---|---|
| Date | 2027-01-01 |
| Compiler | `blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)` |
| Platform | Linux x86-64, glibc 2.39, Clang 18.1.3, `BLOOD_CPU=generic` |
| Clean builds | 2 of 2 passed, binaries identical |

The macOS and Linux arm64 checksums are copied from the release's `SHA256SUMS.txt`. The CI workflow runs the macOS archive. The Linux arm64 archive has not been run. How the compiler's own `#b47e811c` identifier relates to the tag commit is not confirmed. Identical output across different machines or Clang versions is not claimed.

## Upgrade or roll back

1. In `tools/toolchain.json`, update `version`, `source`, `tag_commit` and every `sha256`. Checksums come from the release's `SHA256SUMS.txt`. The tag's commit comes from `git ls-remote https://github.com/anomalyco/blood 'refs/tags/vX.Y.Z*'`. If a `^{}` line is listed, use that one.
2. Set the same version in every `package.blood` under `experiments/`. Where there is a `package.lock`, run `blood pkg update` next to it.
3. Run `python3 tools/toolchain.py --self-test`, then `install` into a new directory and `verify`.

To roll back, revert that commit and install into a new directory.
