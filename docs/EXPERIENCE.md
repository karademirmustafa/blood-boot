# From an empty directory to a verified change

## The first five minutes

Design for three readers. A new developer needs a working example. A maintainer needs a reproducible failure. An agent needs a compact contract and precise test scope.

| Reader task | Design check |
|---|---|
| Decide whether to try it | First screen explains the problem, maturity and supported toolchain. |
| Start a service | One copyable command per step. Show expected output and a request with its response. |
| Change one behavior | Follow the same example from route to validation, data and test. |
| Recover from an error | Stable diagnostic code, what failed, where it failed, next command and expected result. |
| Find a contract | From the README reach any core reference within two links. |
| Upgrade | State the affected version, migration, verification and rollback. |

Use one customer-address example throughout. Separate quickstart, task guides, API reference and architecture decisions. Put the outcome first, then executable steps, then deeper explanation. Use short headings, meaningful links, mobile-friendly tables, readable code lines and text alternatives to diagrams. Avoid badges that add no information, marketing superlatives, repeated boilerplate and screenshots of commands.

## Definition of done

Run every documented example from a clean checkout. Validate links, command help and code snippets in CI. Check narrow terminals, non-interactive execution, NO_COLOR and accessible output without color cues. Keep human diagnostics on stderr and deterministic JSON on stdout in machine mode. Measure time to first successful request, manual edits, failure recovery and context consumed. Record what was actually tested. Do not claim a human usability study from automated timings.
