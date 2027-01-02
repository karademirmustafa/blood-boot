# The same API in Spring Boot

[template-postgres](../../skills/blood-boot/template-postgres) and a [Spring Boot app](src/main/java/app/Application.java) that create and read notes by the same rules, in the same table. The template can also list, change and delete notes. [compare.py](compare.py) sends both the same 22 requests, and they must agree on every status and every successful answer. Only then does it measure.

**Result** · Blood Boot starts in about 25 ms instead of 1.2 to 3.2 seconds, needs 6 to 9 MB of memory instead of 215 to 400 MB, and is about as fast in the first 2 seconds as later. After a warm-up, Spring Boot reaches 67 to 94 percent of its reads per second and 67 to 76 percent of its writes, with 1.3 to 1.9 times the CPU time per read and more than twice as much per write. A first build is much faster with Spring Boot, a build after an edit a little faster with Blood Boot.

**All parts on** · [complete/](complete/main.blood) is the template with everything that a request can pass: sign-in by cookie or token, limits by user, address and path, metrics, `ETag` and a time limit. That costs 1.4 MB of memory and 1.2 MB of binary. With a token, speed and CPU time differ less between the two than between rounds.

- A request with the cookie of `boot.login` needs one more query for the session. In a run of its own, that took 27 µs more CPU time and left 35 percent fewer reads per second.
- Sending a trace, logs and metrics of every request to a collector on the same machine costs about 8 µs more per request and 17 MB, and leaves 19 percent fewer reads and 11 percent fewer writes per second. That is about as many reads as Spring Boot with the AOT cache, which sends nothing.
- Not in this app: the cache, repeat keys and the job queue, which cost something only where an operation uses them.

| | Blood Boot | all parts | all parts, sending telemetry | Spring Boot | virtual threads | AOT cache | AOT cache, small heap |
|---|---|---|---|---|---|---|---|
| Start until the first answer from the database | 23 ms | 27 ms | 20 ms | 3,206 ms | 3,048 ms | 1,297 ms | 1,222 ms |
| Memory after the start | 6.0 MB | 7.4 MB | 7.7 MB | 215 MB | 221 MB | 227 MB | 230 MB |
| Memory after the load | 7.7 MB | 9.2 MB | 26.4 MB | 391 MB | 397 MB | 396 MB | 278 MB |
| Reads per second in the first 2 seconds | 33,714 | 29,988 | 28,697 | 2,285 | 2,445 | 2,056 | 2,087 |
| Reads per second after warm-up | 32,656 | 36,381 | 29,604 | 26,692 | 21,985 | 30,665 | 28,403 |
| Read p99 after warm-up | 2.5 ms | 1.9 ms | 3.2 ms | 4.9 ms | 4.5 ms | 4.2 ms | 4.3 ms |
| CPU time per read | 55 µs | 52 µs | 60 µs | 81 µs | 106 µs | 74 µs | 78 µs |
| Writes per second after warm-up | 15,827 | 16,821 | 15,026 | 11,238 | 10,597 | 11,034 | 12,065 |
| CPU time per write | 66 µs | 66 µs | 73 µs | 163 µs | 160 µs | 165 µs | 149 µs |
| Binary, measured with #203 | 5.4 MB | 6.6 MB | | | | | |
| First build, packages already downloaded | 19.6 s | | | 3.5 s | | | |
| Build after an edit | 2.7 s | | | 3.9 s | | | |
| Image to download, measured with #140 | 12.8 MB | | | 92.9 MB | | | |

Median of three rounds. [results.txt](results.txt) has the ranges and the machine. The ranges overlap for the writes of all Spring Boot columns, and for the reads of Blood Boot with and without all parts.

**Slower reads than in our first measurement** · Since [#180](https://github.com/karademirmustafa/blood-boot/pull/180), one thread holds all connections and hands each request to another, so that a slow query no longer stops the others. Measured right before and after that change, a read costs 9 to 14 µs more CPU time, and there are 10 to 15 percent fewer reads per second with the same number of threads. The change also raised the default from 4 threads to 10, which brought about 60 percent more writes. The rest of the difference to our first numbers is the machine, on which Spring Boot is slower today too.

## How it was measured

- One machine with 4 cores ran the app, PostgreSQL 16 and the load from `wrk` with 32 connections, so the numbers per second are those of the whole machine. During reads it was 80 to 83 percent busy with Blood Boot and 84 to 90 percent with Spring Boot, during writes 73 and 78 to 88 percent.
- Each round started the app anew: 2 seconds of reads, 15 seconds of warm-up, 5 seconds of reads, then 15 seconds of warm-up with writes and 5 seconds of writes.
- Both check a token, use up to 10 database connections and log every request. Blood Boot writes two lines per request, Tomcat one.
- The AOT cache was recorded while the app answered 10 seconds of reads and 10 seconds of writes. Both AOT columns run the extracted jar, the other two the single one. "Small heap" is `-Xmx128m -XX:+UseSerialGC`.
- Memory is the resident size from Linux.
- The limits are so high that the load never reaches them. The collector ran on the same 4 cores and threw everything away.
- Each first build started with the downloaded packages and an empty compiler cache. The [SQLite template](../build-latency/README.md) takes more than twice as long, because the compiler then also builds SQLite's driver and engine from their Blood source.
- The images were measured with #140. They come from the Dockerfiles for [Blood Boot](https://github.com/karademirmustafa/blood-boot/blob/2bd8583/experiments/kubernetes/Dockerfile) at that time and [Spring Boot](Dockerfile), compressed with gzip. They were built by hand, not by the script. A Java runtime with only the needed modules (`jlink`) would make the second one smaller.

## What this does not show

- Spring Boot is mature, and its libraries are tested by many companies. Blood Boot is young and hardly used, and Blood calls its TLS and cryptography unaudited.
- The Spring Boot app is small and has no Spring Security, Actuator or Flyway. We did not try a GraalVM native image, which also starts quickly and needs less memory, nor WebFlux or other tuning.
- The script compares statuses and successful answers, not response headers or error texts.
- One small API on one machine. In a real app, the queries often cost more than either framework.
- We know Blood Boot better than Spring Boot. If the Spring Boot app can be made faster with ordinary settings, please open an issue.

## Run it

Needs [Blood](../toolchain/README.md), Maven, Java 21, `psql` and an empty database. `--measure` takes about 25 minutes, and needs Linux, Java 25 and `wrk`. `--collector` adds the column with telemetry and needs the [collector](../telemetry/README.md#check-it).

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/spring-boot/compare.py .blood-toolchain/blood
python3 experiments/spring-boot/compare.py .blood-toolchain/blood --measure --collector ./otelcol
```
