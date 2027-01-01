# 1. Build an independent framework

Accepted on 2027-01-01 by the maintainer. Evidence: [existing options](../../research/ALTERNATIVES.md) and [one task, three ways](../../experiments/addresses/README.md).

## Decision

Blood Boot is its own framework and does not depend on Moskito. We borrow ideas that worked there: generated resources, `explain`, JSON output for tools, and a guard that runs before the handler. Code copied from it would need its MIT notice, so we write our own.

We build on the official Blood packages (`http`, `sql`, `config`, `otel`, `metrics`) and do not write an HTTP engine or a database driver.

## Why this can work

The comparison showed tuned Moskito about 1.8 times as fast as our prototype on reads. We looked for the cause with one short run per row, on the same machine and with 32 connections:

| Requests per second | Plain Blood | Moskito tuned |
|---|---|---|
| Refused without a token | 178,744 | 138,484 |
| One database query | 39,022 | 74,090 |
| Two database queries | 26,988 | 51,786 |

The official engine is not behind when no database is involved. With a database, both make the same SQLite calls, but the official server sends each response with its own system call while Moskito batches them through `io_uring`. That is our likely explanation, not a proven one. The official `http.serve_sharded_until` can also use several cores, which we have not tried.

## First milestone

An application made from independent modules that a team can run in a container.

| Step | Done when | Issue |
|---|---|---|
| Modules `boot.web`, `boot.auth` and `boot.data` | Each is its own package with tests, the address app passes acceptance with them, and an app can leave any of them out. | [49](https://github.com/karademirmustafa/blood-boot/issues/49) |
| Container | One image, a health check, a separate migration command and a clean stop. | [49](https://github.com/karademirmustafa/blood-boot/issues/49) |
| Several instances | The same app passes acceptance on PostgreSQL with two instances. | [40](https://github.com/karademirmustafa/blood-boot/issues/40) |
| Speed | The gap above is explained, and one server uses several cores. | [37](https://github.com/karademirmustafa/blood-boot/issues/37) |
| Tools for agents | Routes, types, errors and source locations as stable JSON. | [50](https://github.com/karademirmustafa/blood-boot/issues/50) |

Generators come after the modules settle, because generated code is hard to change later. Web pages are a separate project.

## Risks

- We repeat work that Moskito already did. If the address task is not clearly easier or safer with our modules by the end of this milestone, we revisit this decision.
- Blood is pre-alpha and changes often. We pin one version and upgrade on purpose.
- We have no agent measurements, so we make no claim about tokens.
