# 1. Build an independent framework

Accepted on 2027-01-01 by the maintainer. Evidence: [existing options](../../research/ALTERNATIVES.md) and [one task, three ways](../../experiments/addresses/README.md).

## Decision

Blood Boot is its own framework and does not depend on Moskito. We borrow ideas that worked there: generated resources, `explain`, JSON output for tools, and a guard that runs before the handler. Code copied from it would need its MIT notice, so we write our own.

We build on the official Blood packages (`http`, `sql`, `config`, `otel`, `metrics`) and do not write an HTTP engine or a database driver. [Proposal 2](0002-providers.md) would allow a driver where no usable one exists.

## Why this can work

The first comparison showed tuned Moskito about 1.8 times as fast as our prototype on reads. After the fix below it is about 1.3 times. Most of the first gap came from how the prototype started the official server. `http.serve_on_signals` in Blood 0.0.30 waits with `epoll`, while `http.serve_on` uses `io_uring`. Exploratory runs of the same app, 2 s each with `wrk` and 32 connections:

| Requests per second | `serve_on_signals` | `serve_on` | Moskito tuned |
|---|---|---|---|
| Refused without a token | 178,964 | 184,496 | 147,802 |
| One database query | 35,276 | 66,800 | 71,967 |
| Two database queries | 28,428 | 41,204 | 51,434 |

So we do not need our own engine to be close. The rest of the gap grows with each query. The next section shows what a query costs us. Moskito pays less per query with the older Blood release it uses.

## What a database read costs

The address app reads one address with two queries. In Blood 0.0.30 about 46% of the instructions for that request go to handing SQLite's single write connection to each query and back, mostly moving and clearing memory (`callgrind`, 1,000 requests, instructions and not time).

Two settings made reads faster in our tests, and neither is free. Median requests per second, with the lowest and highest round:

| Run | Setting | Reads | Writes |
|---|---|---|---|
| 1 | Default | 36,703 (32,154 to 42,060) | 18,682 (16,694 to 21,187) |
| 1 | `sql.sqlite.Open(path, readers: 1)` | 42,607 (33,008 to 47,146) | 16,380 (15,620 to 18,411) |
| 1 | Moskito tuned | 42,715 (36,632 to 48,067) | 19,685 (18,532 to 23,296) |
| 2 | Default | 38,929 (37,173 to 40,359) | 21,360 (20,281 to 21,629) |
| 2 | `blood build --lto full` | 42,913 (42,826 to 43,808) | 22,538 (22,247 to 24,611) |

Each run is the load test from [the trial `addresses-cost`](../../tools/trials/addresses_cost.blood) with the setting changed by hand, 5 alternating rounds of 3 s on a 4 vCPU Linux VM. Compare only rows of the same run.

- `readers: 1` gives reads a connection of their own. The ranges in run 1 overlap, so the faster reads and slower writes are likely but not certain. CPU time supports the gain: 17.0 µs (15.5 to 18.6) of user time per read instead of 22.4 µs (20.1 to 26.0).
- `--lto full` took 119 s to build instead of 3 s, one build each.

We keep the defaults. Try `readers: 1` when an app mostly reads, and `--lto full` for a release if the longer build is acceptable.

Correction on 2027-01-02: the older Blood release does explain most of Moskito's lead on reads. We had written that a query loop without HTTP takes about the same time with the packages of Blood 0.0.25, which Moskito uses, and 0.0.30. New runs gave 6.1 µs with 0.0.25 and 7.7 µs with 0.0.30 per query ([details](../../experiments/addresses/README.md#results)).

## First milestone

An application made from independent modules that a team can run in a container.

| Step | Done when | Issue |
|---|---|---|
| Modules `boot.web`, `boot.auth` and `boot.data` | Each is its own package with tests, the address app passes acceptance with them, and an app can leave any of them out. | [49](https://github.com/karademirmustafa/blood-boot/issues/49) |
| Container | One image, a health check, a separate migration command and a clean stop. | [49](https://github.com/karademirmustafa/blood-boot/issues/49) |
| Several instances | The same app passes acceptance on PostgreSQL with two instances. | [40](https://github.com/karademirmustafa/blood-boot/issues/40) |
| Speed | The rest of the gap is explained, and one server uses several cores. `http.serve_sharded_until` can do that, but it takes a `Handler`, so our `App` layers need an adapter. | [37](https://github.com/karademirmustafa/blood-boot/issues/37) |
| Tools for agents | Routes, types, errors and source locations as stable JSON. `boot.describe` prints the first three. The compiler's `map` gives the file of each definition and `show` its source, without line numbers. | [50](https://github.com/karademirmustafa/blood-boot/issues/50) |

Generators come after the modules settle, because generated code is hard to change later. Web pages are a separate project.

## Risks

- We repeat work that Moskito already did. If the address task is not clearly easier or safer with our modules by the end of this milestone, we revisit this decision.
- Blood is pre-alpha and changes often. We pin one version and upgrade on purpose.
- We have no agent measurements, so we make no claim about tokens.
