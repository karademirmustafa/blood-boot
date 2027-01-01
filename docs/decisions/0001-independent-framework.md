# 1. Build an independent framework

Accepted on 2027-01-01 by the maintainer. Evidence: [existing options](../../research/ALTERNATIVES.md) and [one task, three ways](../../experiments/addresses/README.md).

## Decision

Blood Boot is its own framework and does not depend on Moskito. We borrow ideas that worked there: generated resources, `explain`, JSON output for tools, and a guard that runs before the handler. Code copied from it would need its MIT notice, so we write our own.

We build on the official Blood packages (`http`, `sql`, `config`, `otel`, `metrics`) and do not write an HTTP engine or a database driver.

## Why this can work

The first comparison showed tuned Moskito about 1.8 times as fast as our prototype on reads. After the fix below it is about 1.3 times. Most of the first gap came from how the prototype started the official server. `http.serve_on_signals` in Blood 0.0.30 waits with `epoll`, while `http.serve_on` uses `io_uring`. Exploratory runs of the same app, 2 s each with `wrk` and 32 connections:

| Requests per second | `serve_on_signals` | `serve_on` | Moskito tuned |
|---|---|---|---|
| Refused without a token | 178,964 | 184,496 | 147,802 |
| One database query | 35,276 | 66,800 | 71,967 |
| Two database queries | 28,428 | 41,204 | 51,434 |

So we do not need our own engine to be close. The rest of the gap grows with each query, and the next section shows where that time goes.

## Where a database read spends its time

The address app reads one address with two queries. In Blood 0.0.30 about 46% of the instructions for that request move and clear memory to hand SQLite's single write connection to each query and take it back (`callgrind`, 1,000 requests). Two settings reduce this, and neither is free:

| Median requests per second | Reads | Writes | Cost |
|---|---|---|---|
| Default | 36,703 | 18,682 | |
| `sql.sqlite.Open(path, readers: 1)` | 42,607 | 16,380 | Writes are about 12% slower |
| Moskito tuned | 42,715 | 19,685 | |
| Default, second run | 38,929 | 21,360 | |
| `blood build --lto full` | 42,913 | 22,538 | The build takes 119 s instead of 3 s |

Each run is the load test from [run.py](../../experiments/addresses/run.py), 5 alternating rounds of 3 s on a 4 vCPU Linux VM. Single rounds differ by up to 30%, so compare only rows from the same run.

We keep the defaults. Use `readers: 1` when an app mostly reads, and `--lto full` for a release if the longer build is acceptable. A query loop without HTTP took about the same time with the packages of Blood 0.0.25, which Moskito uses, and 0.0.30. So we know what a read costs us, but not why Moskito pays less for it.

## First milestone

An application made from independent modules that a team can run in a container.

| Step | Done when | Issue |
|---|---|---|
| Modules `boot.web`, `boot.auth` and `boot.data` | Each is its own package with tests, the address app passes acceptance with them, and an app can leave any of them out. | [49](https://github.com/karademirmustafa/blood-boot/issues/49) |
| Container | One image, a health check, a separate migration command and a clean stop. | [49](https://github.com/karademirmustafa/blood-boot/issues/49) |
| Several instances | The same app passes acceptance on PostgreSQL with two instances. | [40](https://github.com/karademirmustafa/blood-boot/issues/40) |
| Speed | The rest of the gap is explained, and one server uses several cores. `http.serve_sharded_until` can do that, but it takes a `Handler`, so our `App` layers need an adapter. | [37](https://github.com/karademirmustafa/blood-boot/issues/37) |
| Tools for agents | Routes, types, errors and source locations as stable JSON. | [50](https://github.com/karademirmustafa/blood-boot/issues/50) |

Generators come after the modules settle, because generated code is hard to change later. Web pages are a separate project.

## Risks

- We repeat work that Moskito already did. If the address task is not clearly easier or safer with our modules by the end of this milestone, we revisit this decision.
- Blood is pre-alpha and changes often. We pin one version and upgrade on purpose.
- We have no agent measurements, so we make no claim about tokens.
