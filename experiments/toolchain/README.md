# Reproduce the pinned Blood toolchain

Blood is pre-alpha and makes no compatibility promise before 1.0, so Blood Boot pins one exact release. `tools/toolchain.json` records the version, the commit its tag points to, and the SHA-256 of each supported archive.

You need network access to GitHub, and Clang 16 or newer (18 or newer on Linux arm64). Run from the repository root:

```sh
sh tools/install-blood.sh .blood-toolchain
(cd tools/checks && ../../.blood-toolchain/blood run -- probe .blood-toolchain/blood)
```

`install-blood.sh` checks the archive before extracting it and stops on a mismatch. `probe` copies this probe into two clean directories with separate caches. Each time it runs the test, builds the program and checks its output. It then compares the two binaries and prints their digest. It checks the version that the compiler reports, not where the compiler came from, so use the one that `install-blood.sh` created.

## Recorded result

| Item | Value |
|---|---|
| Date | 2027-01-01 |
| Compiler | `blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)` |
| Platform | Linux x86-64, glibc 2.39, Clang 18.1.3, `BLOOD_CPU=generic` |
| Clean builds | 2 of 2 passed, binaries identical |

The macOS and Linux arm64 checksums are copied from the release's `SHA256SUMS.txt`. CI runs both. On Linux arm64 (Ubuntu 24.04, Clang 18.1.3), the CI jobs `verify`, `postgres`, `container` and `kubernetes` passed on 2027-01-02: the modules, both templates, PostgreSQL 16, PgBouncer, TLS, the image and a release in a cluster. Speed on arm64 is not measured. How the compiler's own `#b47e811c` identifier relates to the tag commit is not confirmed. Identical output across different machines or Clang versions is not claimed.

## Upgrade or roll back

```sh
(cd tools/checks && ../../.blood-toolchain/blood run -- pin 0.0.29 .blood-toolchain-0.0.29)
git grep -n '0\.0\.30'   # documentation and results that still name the old version
```

This moves from 0.0.30 to 0.0.29. `pin` needs a clean work tree. It reads the release's tag and `SHA256SUMS.txt`, installs the compiler into the new directory, and changes every project that had the old version, its `package.lock` files included. [Moskito's example](../addresses/README.md) keeps its own version. If it stops halfway, run `git restore .` and delete the new directory.

Then run what CI runs: the commands in [`toolchain.yml`](../../.github/workflows/toolchain.yml), with the new compiler. Recorded results keep the version they were measured with. Blood lists what to change in the code in the `UPGRADE.md` of each release.

To roll back, revert that commit and install into a new directory. To go to a version that was never pinned, run `pin` with it.

Rehearsed on 2027-01-02 on Linux x86-64, from 0.0.30 to 0.0.29 and back. On 0.0.29 everything that CI runs passed, PostgreSQL 16 included, except the container build, which was not run. The code needed no edit. Back on 0.0.30 every file was as before. That says nothing about other versions.
