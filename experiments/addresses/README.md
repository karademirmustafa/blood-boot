# One task, three ways

[TASK.md](TASK.md) adds addresses to an existing customer API. We solved it with plain Blood, with [Moskito](https://github.com/DarthBenro008/moskito) and with a small prototype of Blood Boot. [acceptance.py](acceptance.py) checks each one over real sockets and knows nothing about the code.

**Result** · All three pass. The prototype needs the least application code and serves about 40% more reads per second than our plain version, because its `serve` starts the official server in the faster way. Moskito is slowest with its defaults and fastest when tuned.

## Results

[results.txt](results.txt) has the raw output and the machine. Load comes from `wrk` with 32 connections on the same machine. Timings are the median of three. Brackets show the range where it matters, and the raw output has the rest.

| | Plain Blood | Prototype | Moskito | Moskito tuned |
|---|---|---|---|---|
| Acceptance | Passed | Passed | Passed | Passed |
| Compiler | 0.0.30 | 0.0.30 | 0.0.25 | 0.0.25 |
| Starting app, lines | 114 | 76 | 188 | 188 |
| Lines added for the task | 69 | 53 | 88 | 88 |
| Check after an edit | 0.09 s | 0.08 s | 0.12 s | 0.13 s |
| Build after an edit | 1.2 s | 2.1 s | 5.1 s | 4.8 s |
| Reads per second | 26,991 (26,347 to 27,064) | 38,500 (38,085 to 39,330) | 7,987 (7,249 to 8,183) | 48,334 (44,395 to 48,511) |
| Read p99 | 1.8 ms | 1.4 ms | 7.1 ms | 1.1 ms |
| Writes per second | 15,617 (15,087 to 15,739) | 20,493 (18,576 to 20,509) | 6,060 (5,678 to 6,209) | 21,865 (21,466 to 22,101) |
| Write p99 | 12.4 ms (12.2 to 12.6) | 11.9 ms (11.9 to 13.3) | 16.3 ms (15.2 to 17.1) | 11.5 ms (11.0 to 11.7) |
| Peak memory | 10.4 MB | 11.6 MB | 15.4 MB | 14.3 MB |
| Binary | 5.3 MB | 5.4 MB | 6.5 MB | 6.5 MB |

What limits these numbers:

- "Tuned" turns off request logging and runs handlers on the I/O thread (`log_requests: false`, `workers: 0`). By default Moskito logs every request as JSON and passes it to one of 16 workers. Both Moskito columns also add request IDs and security headers, which the other two do not.
- Moskito uses an older compiler and older official packages. The table compares whole stacks and does not show which part causes a difference.
- Plain Blood uses `http.serve_on_signals`, the documented way to stop cleanly. The prototype uses `http.serve_on` with `io_uring`. That choice explains its lead, and a plain app can make it too. [Decision 1](../../docs/decisions/0001-independent-framework.md) has the details.
- The load generator shares the CPU with the server, and medians on this machine differ by up to 30% between runs. Single runs differ more.
- Line counts leave out tests and the framework, which was 142 lines for the prototype at the time and 3,349 for Moskito. One author wrote all three solutions in one sitting, so they are examples and not a study of developer time.

## Against the project goals

| Goal | What we saw |
|---|---|
| Fast, verified development | The compiler answers in about 0.1 s in every version. Moskito adds generators, `explain` and API checks. We rewrote the address code it generated, which had no per-owner access, nested routes or trimming and limits bytes instead of characters. |
| Safe defaults | Our first plain and prototype versions answered a malformed body before they checked the token. The `Guard` in Moskito had this right from the start. The acceptance checks now cover it. |
| Performance | The prototype reaches about 80% of the reads and 94% of the writes of tuned Moskito without an engine of its own. |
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
