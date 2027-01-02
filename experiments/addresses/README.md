# One task, three ways

[TASK.md](TASK.md) adds addresses to an existing customer API. We solved it with plain Blood, with [Moskito](https://github.com/DarthBenro008/moskito) and with Blood Boot. [acceptance.py](acceptance.py) checks each one over real sockets and knows nothing about the code.

**Result** · All three pass. As a new project comes, Blood Boot serves 3.3 times the reads and 2.9 times the writes of Moskito. Once Moskito runs its handlers without worker threads, it is ahead: 23% on reads and 10% on writes with request logs on both sides. The lead comes from the SQLite package of its older compiler, not from its HTTP engine.

## Results

[results.txt](results.txt) has the raw output and the machine. Load comes from `wrk` with 32 connections on the same machine. Values are medians of three rounds, with the range where it matters.

| | Reads per second | Writes per second | Read p99 | Peak memory |
|---|---|---|---|---|
| **With request logs** | | | | |
| Blood Boot, like a new project | 37,735 (36,181 to 37,764) | 21,453 (20,795 to 22,034) | 1.4 ms | 13.3 MB |
| Moskito, like a new project | 11,293 (10,375 to 11,668) | 7,409 (6,908 to 7,873) | 6.0 ms | 16.1 MB |
| Moskito, `workers: 0` | 46,549 (46,040 to 46,640) | 23,547 (22,779 to 23,587) | 0.9 ms | 16.0 MB |
| **Without request logs** | | | | |
| Blood Boot | 41,737 (39,012 to 41,941) | 22,187 (22,075 to 22,635) | 1.1 ms | 13.6 MB |
| Blood Boot, `readers: 1` | 49,246 (48,643 to 49,591) | 20,785 (20,410 to 20,867) | 1.0 ms | 13.4 MB |
| Moskito, `workers: 0` | 49,044 (48,513 to 49,050) | 24,338 (23,960 to 25,403) | 0.9 ms | 16.3 MB |
| Plain Blood | 26,880 (26,782 to 27,914) | 16,523 (16,434 to 16,875) | 1.9 ms | 11.9 MB |

- **Worker threads:** Moskito passes each request to one of 16 workers by default, so that a slow handler delays nobody else. `workers: 0` gives that up. Blood Boot's `serve` also handles one request at a time. `boot.web.serve_threads` is our answer to slow handlers and is not measured here.
- **Why Moskito leads on reads:** each read makes two queries. One query without HTTP ([query.blood](query.blood)) costs 7.7 µs of CPU with the packages of Blood 0.0.30 and 6.0 µs with those of 0.0.25, which Moskito uses. Two times 1.7 µs is about the whole difference between the two servers. Moskito could not be built with 0.0.30.
- **`readers: 1`:** gives reads a connection of their own. Reads are then level, and writes become 6% slower here and 12% in [earlier runs](../../docs/decisions/0001-independent-framework.md#what-a-database-read-costs). We keep the default. We also tried it in Moskito by hand: reads stayed the same and writes fell by almost half.

| | Plain Blood | Blood Boot | Moskito |
|---|---|---|---|
| Compiler | 0.0.30 | 0.0.30 | 0.0.25 |
| Starting app, lines | 114 | 76 | 188 |
| Lines added for the task | 69 | 53 | 88 |
| Check after an edit | 0.08 s | 0.08 s | 0.10 s |
| Build after an edit | 2.4 s | 2.5 s | 5.4 s |
| Binary | 5.3 MB | 5.4 MB | 6.5 MB |

What limits these numbers:

- All Moskito rows also add request IDs and security headers. Blood Boot adds a request ID only with logs, and no security headers yet.
- Blood Boot's log has two lines per request, Moskito's one. Both went to `/dev/null`.
- Plain Blood uses `http.serve_on_signals`, the documented way to stop cleanly. Blood Boot uses `http.serve_on` with `io_uring`. That choice explains its lead, and a plain app can make it too. [Decision 1](../../docs/decisions/0001-independent-framework.md) has the details.
- The load generator shares the CPU with the server, and results on this machine differ by up to 30% between days. Compare only rows of one run.
- Line counts leave out tests and the framework, and are from 2027-01-01. One author wrote all three solutions in one sitting, so they are examples and not a study of developer time.

## Against the project goals

| Goal | What we saw |
|---|---|
| Fast, verified development | The compiler answers in about 0.1 s in every version. Moskito adds generators, `explain` and API checks. We rewrote the address code it generated, which had no per-owner access, nested routes or trimming and limits bytes instead of characters. |
| Safe defaults | Our first plain and prototype versions answered a malformed body before they checked the token. The `Guard` in Moskito had this right from the start. The acceptance checks now cover it. |
| Performance | Without request logs, the prototype reaches 85% of the reads and 91% of the writes of tuned Moskito without an engine of its own. |
| Easy deployment | Each version is one binary that links only to glibc and reads its settings from environment variables. The prototype and Moskito apply migrations with a separate command, which is safer with several instances. The prototype also has a [container](#container). |
| Independent scaling | Each API runs without a web frontend. SQLite ties all three to one host. The prototype also runs as [two instances on PostgreSQL](#two-instances-on-postgresql). |
| AI-native | Not measured. It needs repeated agent runs with token counts. |

## Container

One image serves the starting version of the prototype and updates its database. It runs without root or a shell, and works with a read-only file system.

```sh
docker build -f experiments/addresses/Dockerfile -t customers .
docker run --rm --read-only -v customers:/app/data customers migrate
docker run --read-only -p 127.0.0.1:8080:8080 -v customers:/app/data -e API_TOKENS=ada=secret customers
curl http://localhost:8080/healthz
```

Run `migrate` once per release, before the new version starts. `/healthz` shows that the process answers and does not check the database: without `migrate`, requests for data fail while it still returns 200. Outside a container the server accepts only local connections unless `HOST` says otherwise. It has no TLS, so put it behind a proxy that does.

[container.py](container.py) checks that the image does not run as root, migrates twice without harm, serves with a read-only file system, stops cleanly and keeps its data in a new container.

Docker's default security profile blocks `io_uring`, so the server falls back to `epoll`. One 3 s run of a single-query read on Linux gave 33,808 requests per second in a default container and 60,818 without the profile. The timings above come from outside a container. Keep the profile, because it protects the host.

## Two instances on PostgreSQL

The prototype passes the same acceptance checks as two instances on one PostgreSQL 16 database, with each request going to the other instance than the one before. That includes the upgrade from the starting version, a restart and a clean stop of both.

[postgres.patch](postgres.patch) changes the dependencies, settings and start of the app, and `run.py` replaces the types of its id columns and takes the workspace and lock files from the [PostgreSQL example](../postgres/README.md). The handlers and their queries stay as they are. We did not measure this version. Use a new, empty database for each run.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/empty?sslmode=disable'
python3 experiments/addresses/run.py .blood-toolchain/blood --postgres
```

## Run it

Needs Blood from [tools/toolchain.py](../../tools/toolchain.py).

```sh
python3 experiments/addresses/run.py .blood-toolchain/blood
```

To include Moskito, build its CLI at [`df63ca4`](https://github.com/DarthBenro008/moskito/tree/df63ca43a578967bf6e4227321d16d0eda8e6b8b), run `moskito new sample` and pass that folder with Blood 0.0.25. `--measure` adds the timings and needs Linux and `wrk`.

```sh
python3 experiments/addresses/run.py .blood-toolchain/blood --moskito sample path/to/blood-0.0.25 --measure
```

`run.py` adds the modules from [packages](../../packages/README.md) to `boot/`, so that folder does not build alone. Each folder holds the starting version and its patch of the same name holds the solution. `moskito/` and `moskito.patch` contain code generated by Moskito under its [MIT license](moskito/LICENSE).
