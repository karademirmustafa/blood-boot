# The same API in Spring Boot

[template-postgres](../../skills/blood-boot/template-postgres) and a [Spring Boot app](src/main/java/app/Application.java) that create and read notes by the same rules, in the same table. The template can also list, change and delete notes, which it could not when these numbers were measured. [compare.py](compare.py) sends both the same 22 requests, and they must agree on every status and every successful answer. Only then does it measure.

**Result** · Blood Boot starts in 14 ms instead of 1.1 to 2.8 seconds, needs 6 MB of memory instead of 300 to 430 MB, and is as fast in the first 2 seconds as later. After a warm-up, Spring Boot reaches 48 to 61 percent of its reads per second. Writes are about equally fast, but cost Spring Boot more than twice the CPU time. A first build is much faster with Spring Boot, a build after an edit a little faster with Blood Boot.

| | Blood Boot | Spring Boot | virtual threads | AOT cache | AOT cache, small heap |
|---|---|---|---|---|---|
| Start until the first answer from the database | 14 ms | 2,781 ms | 2,585 ms | 1,062 ms | 1,061 ms |
| Memory after the start | 5.7 MB | 223 MB | 218 MB | 226 MB | 223 MB |
| Memory after the load | 5.9 MB | 430 MB | 433 MB | 395 MB | 303 MB |
| Reads per second in the first 2 seconds | 54,055 | 2,325 | 2,993 | 2,323 | 2,175 |
| Reads per second after warm-up | 54,240 | 31,542 | 26,111 | 33,272 | 31,155 |
| Read p99 after warm-up | 1.4 ms | 4.0 ms | 3.9 ms | 3.7 ms | 4.0 ms |
| CPU time per read | 30 µs | 72 µs | 94 µs | 68 µs | 72 µs |
| Writes per second after warm-up | 13,496 | 13,194 | 12,395 | 13,962 | 12,830 |
| CPU time per write | 52 µs | 138 µs | 147 µs | 134 µs | 143 µs |
| First build, packages already downloaded | 14.8 s | 3.1 s | | | |
| Build after an edit | 2.3 s | 3.1 s | | | |
| Image to download | 12.8 MB | 92.9 MB | | | |

Median of three rounds. [results.txt](results.txt) has the ranges and the machine. The ranges of the writes overlap for Spring Boot with its defaults and with the AOT cache. Virtual threads and the small heap are a little behind.

## How it was measured

- One machine with 4 cores ran the app, PostgreSQL 16 and the load from `wrk` with 32 connections, so the numbers per second are those of the whole machine. During reads it was 79 percent busy with Blood Boot and 85 to 93 percent with Spring Boot. During writes it was 49 and 80 to 90 percent busy, so Blood Boot was probably waiting for PostgreSQL to save.
- Each round started the app anew: 2 seconds of reads, 15 seconds of warm-up, 5 seconds of reads, then 15 seconds of warm-up with writes and 5 seconds of writes.
- Both check a token, use up to 10 database connections and log every request. Blood Boot writes two lines per request, Tomcat one.
- The AOT cache was recorded while the app answered 10 seconds of reads and 10 seconds of writes. Both AOT columns run the extracted jar, the other two the single one. "Small heap" is `-Xmx128m -XX:+UseSerialGC`.
- Memory is the resident size from Linux.
- The start of Blood Boot was measured before the app checked its migrations at the start. On another machine that added about 6 ms with PostgreSQL.
- Each first build started with the downloaded packages and an empty compiler cache. The [SQLite template](../build-latency/README.md) takes about 48 seconds instead of 15, because the compiler then also builds SQLite's driver and engine from their Blood source.
- The images come from these Dockerfiles for [Blood Boot](../../skills/blood-boot/template-postgres/Dockerfile) and [Spring Boot](Dockerfile), compressed with gzip. They were built by hand, not by the script. A Java runtime with only the needed modules (`jlink`) would make the second one smaller.

## What this does not show

- Spring Boot is mature, and its libraries are tested by many companies. Blood Boot is a preview, and Blood calls its TLS and cryptography unaudited.
- The Spring Boot app is small and has no Spring Security, Actuator or Flyway. We did not try a GraalVM native image, which also starts quickly and needs less memory, nor WebFlux or other tuning.
- The script compares statuses and successful answers, not response headers or error texts.
- One small API on one machine. In a real app, the queries often cost more than either framework.
- We know Blood Boot better than Spring Boot. If the Spring Boot app can be made faster with ordinary settings, please open an issue.

## Run it

Needs [Blood](../toolchain/README.md), Maven, Java 21, `psql` and an empty database. `--measure` takes about 15 minutes, and needs Linux, Java 25 and `wrk`.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/spring-boot/compare.py .blood-toolchain/blood
python3 experiments/spring-boot/compare.py .blood-toolchain/blood --measure
```
