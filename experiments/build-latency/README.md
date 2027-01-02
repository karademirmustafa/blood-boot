# How long a change takes

An agent or a person waits for the compiler after every edit. This trial times that wait with the [SQLite template](../../skills/blood-boot/template) of the skill, a small API with one resource and one test.

**Result** · Run `blood check` once before you start editing. In a project that was only ever tested, `blood test` takes 14.1 s after a one-line edit. In a project that was checked first, it takes 3.8 s, or 2.9 s with a check before the test. The first check adds 4 to 6 s to the first run.

| First | Clean | No change | After the edit | One line changed |
|---|---|---|---|---|
| `blood check` | 11.95 s (11.70 to 13.00) | 0.06 s (0.05 to 0.06) | `blood check` | 0.98 s (0.89 to 1.04) |
| `blood test` | 20.44 s (20.18 to 22.27) | 0.72 s (0.71 to 0.78) | `blood test` | 14.12 s (13.42 to 14.58) |
| `blood test` | 19.16 s (19.10 to 20.40) | 0.70 s (0.69 to 0.75) | `blood check && blood test` | 12.36 s (12.32 to 12.47) |
| `blood check && blood test` | 24.74 s (24.67 to 25.11) | 0.80 s (0.79 to 0.81) | `blood test` | 3.75 s (3.63 to 3.85) |
| `blood check && blood test` | 24.75 s (24.44 to 24.97) | 0.77 s (0.76 to 0.79) | `blood check && blood test` | 2.91 s (2.78 to 2.93) |
| `blood build --dev` | 20.03 s (20.01 to 21.12) | 0.08 s (0.08 to 0.09) | `blood build --dev` | 1.74 s (1.64 to 1.83) |
| `blood build` | 48.47 s (46.91 to 49.82) | 0.09 s (0.08 to 0.09) | `blood build` | 3.76 s (3.63 to 3.87) |

Median and range of three runs with Blood 0.0.30 on a shared 4 vCPU Linux machine (Intel Xeon, 2.1 GHz, 15 GB). Each run has its own project folder and cache. "Clean" has the downloaded packages and nothing else. "No change" repeats the first commands. The edit changed the longest note from 200 to 300 characters in one handler. That limit has since moved to the type, so [the trial](../../tools/trials/measures.blood) now edits the line that trims the note in two handlers.

The wait does not go away by itself. In a single run by hand, a second edit without a check took 14.3 s again, and the edits after one `blood check` took 4.6 s and 3.7 s.

Why `blood test` alone does not save the work that `blood check` saves is a question for the compiler. We did not look into it. `blood test --self-profile` shows the time of each stage.

## Run it

It takes about 11 minutes and needs the [pinned toolchain](../toolchain/README.md):

```sh
(cd tools/trials && PATH=$PWD/../../.blood-toolchain:$PATH blood run -- build-latency)
```

## Limits

- One small project on one machine. Larger projects and macOS are not measured.
- The linked C libraries of the PostgreSQL template are not part of it.
- Only an edit inside handlers. Edits to a type, a signature or a migration may take longer. `blood lint` is not timed.
- The commands ran in the same order each time, and the file cache of the system was not cleared.
- It compares Blood commands with each other, not with other languages or frameworks.
