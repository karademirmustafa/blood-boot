# How long a change takes

An agent or a person waits for the compiler after every edit. This trial times that wait with the [SQLite template](../../skills/blood-boot/template) of the skill, a small API with one resource and one test.

**Result** · Run `blood check` before `blood test`. After a one-line edit both together take 3.3 s, and `blood test` in a project that was never checked takes 14.1 s.

| Command | Clean | No change | One line changed |
|---|---|---|---|
| `blood check` | 11.44 s (11.22 to 11.80) | 0.05 s (0.05 to 0.05) | 0.99 s (0.89 to 1.00) |
| `blood test` | 21.71 s (20.27 to 22.31) | 0.74 s (0.72 to 0.81) | 14.11 s (13.83 to 14.20) |
| `blood check && blood test` | 26.92 s (26.19 to 28.10) | 0.92 s (0.85 to 0.99) | 3.34 s (3.09 to 3.45) |
| `blood build --dev` | 22.49 s (22.48 to 22.95) | 0.09 s (0.09 to 0.11) | 2.10 s (1.73 to 2.13) |
| `blood build` | 49.07 s (46.69 to 51.69) | 0.09 s (0.08 to 0.18) | 4.25 s (3.43 to 4.64) |

Median and range of three runs with Blood 0.0.30 on a shared 4 vCPU Linux machine (Intel Xeon, 2.1 GHz, 15 GB). Each run has its own project folder and cache. "Clean" has the downloaded packages and nothing else. The edit changes the longest note from 200 to 300 characters.

The compiler's own profile of a slow `blood test` shows about 11.5 of 17.6 s in its check stage, which went through the code of the packages again. The test itself ran for 8 ms. Why `blood test` alone does not reuse that work is a question for the compiler. We did not look into it.

## Run it

It takes about 8 minutes and needs the [pinned toolchain](../toolchain/README.md):

```sh
python3 experiments/build-latency/measure.py .blood-toolchain/blood
```

## Limits

- One small project on one machine. Larger projects and macOS are not measured.
- The linked C libraries of the PostgreSQL template are not part of it.
- It compares Blood commands with each other, not with other languages or frameworks.
