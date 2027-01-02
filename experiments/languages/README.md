# The same API in Go, Rust, .NET, Node.js and Python

[template-postgres](../../skills/blood-boot/template-postgres) compared with a widely used framework of each language, and with [plain Blood](blood/app/main.blood) without our modules. Each app creates and reads notes. The template can also list, change and delete them, which it could not when these numbers were measured. [compare.py](compare.py) sends all of them the same 22 requests, and they must agree on every status and every successful answer. Only then does it measure. [Spring Boot](../spring-boot/README.md) has a page of its own.

**Result** · Blood Boot answers the most reads per second of these frameworks, about 1.3 times as many as Node.js with 4 processes and 1.4 times as many as Rust, and uses the least CPU time. It needs 4 MB of memory, about as little as Rust. With its default of 4 threads, Rust writes faster and Go about as fast. With 10 threads, Blood Boot writes the fastest. After an edit, only Go builds clearly faster, and .NET has the fastest first build.

**Measured before [#180](https://github.com/karademirmustafa/blood-boot/pull/180)** · Since then, Blood Boot answers [10 to 15 percent fewer reads per second](../spring-boot/README.md), so Node.js with 4 processes may now read as fast. The other apps have not changed.

| | Start | Memory after load | Reads per second | Read p99 | CPU per read | Writes per second | CPU per write |
|---|---|---|---|---|---|---|---|
| Blood Boot | 12 ms | 3.6 MB | 61,633 | 1.1 ms | 26 µs | 19,122 | 39 µs |
| Blood Boot, 10 threads | 16 ms | 5.1 MB | 57,006 | 1.4 ms | 31 µs | 26,876 | 39 µs |
| plain Blood | 11 ms | 3.4 MB | 67,074 | 1.1 ms | 22 µs | 19,852 | 36 µs |
| Rust (axum) | 12 ms | 5.3 MB | 43,602 | 2.0 ms | 42 µs | 22,694 | 51 µs |
| Go (Gin) | 32 ms | 27 MB | 38,476 | 3.8 ms | 52 µs | 19,426 | 73 µs |
| .NET (ASP.NET Core) | 585 ms | 79 MB | 31,683 | 2.9 ms | 65 µs | 17,825 | 92 µs |
| .NET native | 72 ms | 38 MB | 30,922 | 3.3 ms | 66 µs | 16,424 | 93 µs |
| Node.js (Fastify) | 328 ms | 162 MB | 15,444 | 3.5 ms | 67 µs | 13,246 | 78 µs |
| Node.js, 4 processes | 356 ms | 399 MB | 48,290 | 2.0 ms | 54 µs | 16,882 | 121 µs |
| Python (FastAPI), 4 processes | 720 ms | 227 MB | 9,526 | 46.8 ms | 295 µs | 7,518 | 337 µs |

Median of three rounds. The app had answered reads for 10 seconds before the reads, and writes for 8 seconds before the writes. "Start" ends with the first answer from the database. [results.txt](results.txt) has the ranges, the speed in the first 2 seconds and the versions.

| | First build, packages already downloaded | Build after an edit | Program |
|---|---|---|---|
| Blood Boot | 15.2 s | 2.3 s | 4.8 MB |
| plain Blood | 13.7 s | 1.9 s | 4.7 MB |
| Rust | 29.3 s | 12.2 s | 2.8 MB |
| Rust, default release profile | 25.4 s | 4.1 s | not measured |
| Go | 25.7 s | 1.1 s | 36.6 MB |
| .NET | 7.6 s | 2.0 s | needs the .NET runtime |
| .NET native | 41.7 s | 33.4 s | 18.6 MB |

Release builds: one first build, and the median of three after an edit. Our [Rust profile](rust/Cargo.toml) asks for more optimization than the default one, which takes longer to build. Node.js and Python have nothing to build.

## What we learned about Blood Boot

- **Writes need more threads.** A thread waits while PostgreSQL saves, so 4 threads have at most 4 writes in flight, while the others have up to 10 or 12. With `THREADS=10`, the size of the database pool, writes rise by about 40 percent and reads fall by about 8. 16 threads were no better in a short test.
- **The write speed with 4 threads varies.** In the earliest of [three runs](results.txt), when the machine was less steady, its median was only 4,993 per second, behind all but Python. Saving was probably slower then, which hurts most when few writes are in flight.
- **Our modules cost a little.** In the last two runs, plain Blood answered about 9 percent more reads and used 3 µs less CPU time for each. In the earliest run it was the slower one, so take this as a rough size. Our modules write a second log line per request and add request IDs, error details and settings for web origins.

## How it was measured

- One machine with 4 cores ran the app, PostgreSQL 16 and the load from `wrk` with 32 connections, as in the [Spring Boot comparison](../spring-boot/README.md#how-it-was-measured). Each round started the app anew, and every second round ran in the opposite order.
- All of them check a token, log every request and send one prepared statement per request. Each uses up to 10 database connections, or 3 in each of 4 processes. Blood Boot and Node.js write two log lines per request, .NET one entry of seven lines, and the others one line.
- Memory is the proportional share (PSS) of all processes of an app. The Spring Boot page counts shared libraries in full, so its number for Blood Boot is higher.
- Where we knew an ordinary setting that is faster, we used it. The Rust app uses `tokio-postgres` instead of SQLx, and .NET its HTTP logging instead of its default request log. .NET and Python would also reset the database connection after each request. The other drivers do not, so we turned it off: reads rose by about 30 percent for .NET and 40 percent for Python. In exchange, Python's slowest requests got slower. Its p99 for reads was 13 to 17 ms with the reset and 21 to 56 ms without it, and we don't know why.
- In short tests without any request log, Rust, Go, .NET and plain Blood each read a little faster, and their order stayed the same. The short tests are at the end of [results.txt](results.txt).

## What this does not show

- The others are mature and widely used. Blood Boot is young and hardly used, and Blood calls its TLS and cryptography unaudited.
- One small API on one machine, which the app shares with the database and the load. In a real app, the queries often cost more than any of these frameworks.
- Each language has faster and slower frameworks than the one we chose, and we know Blood Boot better than the others. If one of them can be made faster with ordinary settings, please open an issue.
- The script compares statuses and successful answers, not response headers or error texts.

## Run it

Needs [Blood](../toolchain/README.md), Go 1.27, Rust, .NET 10, Node.js 26, Python 3.14, `psql` and an empty database. `--measure` also needs Linux and `wrk`. It takes about 20 minutes, `--builds` about 6.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/languages/compare.py .blood-toolchain/blood
python3 experiments/languages/compare.py .blood-toolchain/blood --measure --builds
```
