# The same API in Go, Rust, .NET, Node.js and Python

[template-postgres](../../skills/blood-boot/template-postgres) and the same API with a widely used framework of each language, and with [plain Blood](blood/app/main.blood) without our modules. [compare.py](compare.py) sends all of them the same 22 requests, and they must agree on every status and every successful answer. Only then does it measure. [Spring Boot](../spring-boot/README.md) has a page of its own.

**Result** · Blood Boot answers the most reads per second of these frameworks, 1.3 to 1.4 times as many as Node.js with 4 processes and Rust, and uses the least CPU time. It needs 4 MB of memory, about as little as Rust. With its default of 4 threads, Rust writes faster. With 10 threads, Blood Boot does. Our modules cost about 9 percent of the reads of plain Blood. After an edit, only Go builds clearly faster, and .NET has the fastest first build.

| | Start | Memory after load | Reads per second | Read p99 | CPU per read | Writes per second | CPU per write |
|---|---|---|---|---|---|---|---|
| Blood Boot | 12 ms | 3.7 MB | 58,054 | 1.2 ms | 27 µs | 18,909 | 39 µs |
| Blood Boot, 10 threads | 14 ms | 5.1 MB | 53,380 | 1.7 ms | 34 µs | 24,507 | 42 µs |
| plain Blood | 8 ms | 3.4 MB | 63,517 | 1.2 ms | 24 µs | 17,435 | 40 µs |
| Rust (axum) | 11 ms | 5.3 MB | 41,807 | 2.0 ms | 43 µs | 21,226 | 54 µs |
| Go (Gin) | 34 ms | 28 MB | 36,025 | 4.0 ms | 55 µs | 17,275 | 79 µs |
| .NET (ASP.NET Core) | 566 ms | 79 MB | 22,962 | 3.5 ms | 77 µs | 12,028 | 117 µs |
| .NET native | 89 ms | 39 MB | 20,216 | 4.4 ms | 83 µs | 12,324 | 117 µs |
| Node.js (Fastify) | 314 ms | 161 MB | 15,419 | 3.1 ms | 67 µs | 13,612 | 76 µs |
| Node.js, 4 processes | 370 ms | 406 MB | 43,919 | 2.8 ms | 59 µs | 15,010 | 134 µs |
| Python (FastAPI), 4 processes | 764 ms | 227 MB | 7,741 | 13.6 ms | 396 µs | 5,011 | 395 µs |

Median of three rounds, after 10 seconds of warm-up. "Start" ends with the first answer from the database. [results.txt](results.txt) has the ranges, the speed in the first 2 seconds and the versions.

| | First build, packages already downloaded | Build after an edit | Program |
|---|---|---|---|
| Blood Boot | 15.5 s | 2.3 s | 4.8 MB |
| plain Blood | 13.6 s | 1.9 s | 4.7 MB |
| Rust | 28.8 s | 12.4 s | 2.8 MB |
| Go | 25.3 s | 1.1 s | 36.6 MB |
| .NET | 7.7 s | 2.2 s | needs the .NET runtime |
| .NET native | 33.9 s | 33.2 s | 18.6 MB |

One first build, and the median of three after an edit. Node.js and Python have nothing to build.

## What we learned about Blood Boot

- **Writes need more threads.** A thread waits while PostgreSQL saves, so 4 threads have at most 4 writes in flight, while the others have up to 10 or 12. With `THREADS=10`, the size of the database pool, writes rise by about 30 percent and reads fall by about 8. 16 threads were no better in a short test.
- **The write speed with 4 threads varies.** In [an earlier run](results.txt), when the machine was less steady, its median was only 4,993 per second, behind all but Python. Saving was probably slower then, which hurts most when few writes are in flight.
- **Our modules cost 3 µs of CPU time per read.** They add request IDs, error details and settings for web origins that the plain version lacks.

## How it was measured

- One machine with 4 cores ran the app, PostgreSQL 16 and the load from `wrk` with 32 connections, as in the [Spring Boot comparison](../spring-boot/README.md#how-it-was-measured). Each round started the app anew, and every second round ran in the opposite order.
- All of them check a token, log every request and prepare their statements. Each uses up to 10 database connections, or 3 in each of 4 processes.
- Memory counts all processes of an app, and memory that they share once. The Spring Boot page counts shared libraries in full, so its number for Blood Boot is higher.
- Where we knew an ordinary choice that is faster, we took it: `tokio-postgres` instead of SQLx, and .NET's HTTP logging instead of its default request log. In short tests without any request log, Rust, Go, .NET and plain Blood were each about 5 to 15 percent faster, and their order stayed the same.

## What this does not show

- The others are mature and widely used. Blood Boot is at the feasibility stage, and Blood calls its TLS and cryptography unaudited.
- One small API on one machine, which the app shares with the database and the load. In a real app, the queries often cost more than any of these frameworks.
- Each language has faster and slower frameworks than the one we chose, and we know Blood Boot better than the others. If one of them can be made faster with ordinary settings, please open an issue.
- The script compares statuses and successful answers, not response headers or error texts.

## Run it

Needs [Blood](../toolchain/README.md), Go 1.27, Rust, .NET 10, Node.js 26, Python 3.14, `psql` and an empty database. `--measure` also needs Linux and `wrk`. It takes about 20 minutes, `--builds` about 5.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/languages/compare.py .blood-toolchain/blood
python3 experiments/languages/compare.py .blood-toolchain/blood --measure --builds
```
