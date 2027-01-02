# One task, three ways

[TASK.md](TASK.md) adds addresses to an existing customer API. We solved it with plain Blood, with [Moskito](https://github.com/DarthBenro008/moskito) and with Blood Boot. [One set of checks](../../tools/trials/addresses.blood) tests each one over real sockets and knows nothing about the code.

**Result** · All three pass. With default settings, Blood Boot serves 2.6 times the reads and 2.3 times the writes of Moskito. Moskito's default uses 16 worker threads so that a slow handler delays nobody, and Blood Boot's does not. Without those threads Moskito is ahead, by 26% on reads and 5% on writes. Cheaper queries in the older Blood release it uses account for most of its lead on reads without request logs.

## Results

[results.txt](results.txt) has the raw output and the machine. Load comes from `wrk` with 32 connections on the same machine. Values are medians of three rounds, with the range where it matters.

| | Reads per second | Writes per second | Read p99 | Peak memory |
|---|---|---|---|---|
| **With request logs** | | | | |
| Blood Boot, like a new project | 36,871 (32,859 to 38,123) | 22,418 (19,553 to 22,499) | 1.8 ms | 13.5 MB |
| Moskito, like a new project | 14,269 (13,234 to 14,581) | 9,586 (9,160 to 9,700) | 3.7 ms | 16.7 MB |
| Moskito, `workers: 0` | 46,373 (45,910 to 46,524) | 23,496 (23,484 to 24,063) | 1.0 ms | 16.1 MB |
| **Without request logs** | | | | |
| Blood Boot | 41,364 (41,359 to 41,645) | 23,833 (23,094 to 23,877) | 1.2 ms | 13.9 MB |
| Blood Boot, `readers: 1` | 48,242 (46,478 to 48,659) | 20,661 (20,398 to 20,912) | 1.0 ms | 13.4 MB |
| Moskito, `workers: 0` | 49,115 (49,040 to 49,166) | 24,639 (23,669 to 24,787) | 0.9 ms | 16.2 MB |
| Plain Blood | 26,927 (26,556 to 26,984) | 17,242 (17,203 to 17,467) | 1.8 ms | 11.9 MB |

- **Worker threads:** Moskito passes each request to one of 16 workers by default, so that a slow handler delays nobody else. `workers: 0` gives that up. Blood Boot's `serve` also handles one request at a time. `boot.web.serve_threads` is our answer to slow handlers and is not measured here.
- **Why tuned Moskito leads on reads:** without logs, a read takes 24.2 µs in Blood Boot and 20.4 µs in Moskito. Each read makes two queries, and one query without HTTP ([query.blood](query.blood)) costs 7.7 µs of CPU with Blood 0.0.30 and its packages, and 6.1 µs with Blood 0.0.25, which Moskito uses. That covers 3.2 of the 3.8 µs. Moskito could not be built with 0.0.30, so we cannot test this directly. With logs the gap is 5.6 µs, and we did not look into the rest of it or into writes.
- **`readers: 1`:** gives reads a connection of their own. Reads are then almost level, and writes become 13% slower. We keep the default. We also tried it in Moskito by hand, in 5 rounds: reads went from 48,951 to 47,183 and writes from 24,458 to 13,634.

| | Plain Blood | Blood Boot | Moskito |
|---|---|---|---|
| Compiler | 0.0.30 | 0.0.30 | 0.0.25 |
| Starting app, lines | 114 | 76 | 188 |
| Lines added for the task | 69 | 53 | 88 |
| Check after an edit | 0.09 s | 0.08 s | 0.09 s |
| Build after an edit | 1.2 s | 1.3 s | 4.4 s |
| Binary | 5.3 MB | 5.4 MB | 6.5 MB |

What limits these numbers:

- All Moskito rows also add request IDs and security headers. Blood Boot adds a request ID only with logs, and no security headers, which the templates add since this measurement.
- Blood Boot's log has two lines per request, Moskito's one. Both went to `/dev/null`.
- Plain Blood uses `http.serve_on_signals`, the documented way to stop cleanly. Blood Boot uses `http.serve_on` with `io_uring`. That choice explains its lead, and a plain app can make it too. [Decision 1](../../docs/decisions/0001-independent-framework.md) has the details.
- The load generator shares the CPU with the server, and results on this machine differ by up to 30% between runs. Compare only rows of one run. An earlier run on the same day gave 3.3 and 2.9 times instead of 2.6 and 2.3, so read those ratios as roughly two to three times.
- Line counts leave out tests and the framework, and are from 2027-01-01. One author wrote all three solutions in one sitting, so they are examples and not a study of developer time.

## Against the project goals

| Goal | What we saw |
|---|---|
| Fast, verified development | The compiler answers in about 0.1 s in every version. Moskito adds generators, `explain` and API checks. We rewrote the address code it generated, which had no per-owner access, nested routes or trimming and limits bytes instead of characters. |
| Safe defaults | Our first versions in plain Blood and Blood Boot answered a malformed body before they checked the token. The `Guard` in Moskito had this right from the start. The acceptance checks now cover it. |
| Performance | Without request logs, Blood Boot reaches 84% of the reads and 97% of the writes of tuned Moskito without an engine of its own. |
| Easy deployment | Each version is one binary that links only to glibc and reads its settings from environment variables. Blood Boot and Moskito apply migrations with a separate command, which is safer with several instances. Blood Boot also has a [container](#container). |
| Independent scaling | Each API runs without a web frontend. SQLite ties all three to one host. Blood Boot also runs as [two instances on PostgreSQL](#two-instances-on-postgresql). |
| AI-native | Not measured. It needs repeated agent runs with token counts. |

## Container

One image serves the starting version of Blood Boot's app and updates its database. It runs without root or a shell, and works with a read-only file system.

```sh
docker build -f experiments/addresses/Dockerfile -t customers .
docker run --rm --read-only -v customers:/app/data customers migrate
docker run --read-only -p 127.0.0.1:8080:8080 -v customers:/app/data -e API_TOKENS=ada=secret customers
curl http://localhost:8080/healthz
```

Run `migrate` once per release, before the new version starts. `/healthz` shows that the process answers and does not check the database: without `migrate`, requests for data fail while it still returns 200. Outside a container the server accepts only local connections unless `HOST` says otherwise. It has no TLS, so put it behind a proxy that does.

[A trial](../../tools/trials/container.blood), `IMAGE=customers blood run -- container` in `tools/trials`, checks that the image does not run as root, migrates twice without harm, serves with a read-only file system, stops cleanly and keeps its data in a new container.

Docker's default security profile blocks `io_uring`, so the server falls back to `epoll`. One 3 s run of a single-query read on Linux gave 33,808 requests per second in a default container and 60,818 without the profile. The timings above come from outside a container. Keep the profile, because it protects the host.

## Two instances on PostgreSQL

The Blood Boot app passes the same acceptance checks as two instances on one PostgreSQL 16 database, with each request going to the other instance than the one before. That includes the upgrade from the starting version, a restart and a clean stop of both.

[postgres.patch](postgres.patch) changes the dependencies, settings and start of the app, and the trial replaces the types of its id columns and takes the workspace and lock files from the [PostgreSQL example](../postgres/README.md). The handlers and their queries stay as they are. We did not measure this version. Use a new, empty database for each run.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/empty?sslmode=disable'
(cd tools/trials && PATH=$PWD/../../.blood-toolchain:$PATH blood run -- addresses-postgres)
```

## Run it

Needs Blood from [tools/install-blood.sh](../../tools/install-blood.sh).

```sh
(cd tools/trials && PATH=$PWD/../../.blood-toolchain:$PATH blood run -- addresses)
```

To include Moskito, build its CLI at [`df63ca4`](https://github.com/DarthBenro008/moskito/tree/df63ca43a578967bf6e4227321d16d0eda8e6b8b), run `moskito new sample` and name that folder and Blood 0.0.25, both with their full path. `addresses-cost` also takes the times, and needs Linux and `wrk`. Without `MOSKITO` it leaves Moskito out.

```sh
(cd tools/trials && SECONDS=4 MOSKITO=/path/to/sample MOSKITO_BLOOD=/path/to/blood-0.0.25 PATH=$PWD/../../.blood-toolchain:$PATH blood run -- addresses-cost)
```

The trial adds the modules from [packages](../../packages/README.md) to `boot/`, so that folder does not build alone. Each folder holds the starting version and its patch of the same name holds the solution. `moskito/` and `moskito.patch` contain code generated by Moskito under its [MIT license](moskito/LICENSE).
