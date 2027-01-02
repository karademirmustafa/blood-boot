# The same API in Spring Boot

[template-postgres](../../skills/blood-boot/template-postgres) and a [Spring Boot app](src/main/java/app/Application.java) with the same routes, rules and table. [compare.py](compare.py) sends both the same 19 requests, and they must agree on every status and every successful answer. Only then does it measure.

**Result** · Blood Boot starts in 16 ms instead of 1.2 to 2.8 seconds, needs about 4 MB of memory instead of 300 to 380 MB, and is as fast on the first request as later. After a warm-up, Spring Boot reaches about two thirds of its reads and nearly the same writes, where PostgreSQL is the limit.

| | Blood Boot | Spring Boot | with AOT cache and virtual threads | with AOT cache and a small heap |
|---|---|---|---|---|
| Start until the first answer from the database | 16 ms | 2,759 ms | 1,267 ms | 1,181 ms |
| Memory after the start | 3.4 MB | 218 MB | 239 MB | 226 MB |
| Memory after the load | 3.6 MB | 384 MB | 358 MB | 297 MB |
| Reads per second in the first 2 seconds | 50,941 | 2,358 | 3,285 | 2,504 |
| Reads per second after warm-up | 52,464 | 35,067 | 26,042 | 36,044 |
| Read p99 after warm-up | 1.4 ms | 3.5 ms | 3.7 ms | 3.6 ms |
| CPU time per read | 31 µs | 62 µs | 93 µs | 62 µs |
| Writes per second after warm-up | 15,106 | 14,360 | 13,100 | 14,566 |
| CPU time per write | 49 µs | 126 µs | 137 µs | 122 µs |
| First build, packages already downloaded | 7.2 s | 3.6 s | | |
| Build after an edit | 1.6 s | 3.5 s | | |
| Image to download | 12.7 MB | 92.9 MB | | |

Median of three rounds. [results.txt](results.txt) has the ranges and the machine. Differences of a few percent, such as those between the writes, are within them.

## How it was measured

- One machine with 4 cores ran the app, PostgreSQL 16 and the load from `wrk` with 32 connections. Each round started the app anew: 2 seconds of reads, 15 seconds of warm-up, 5 seconds of reads, then the same for writes.
- Both check a token, use up to 10 database connections and log every request. Blood Boot writes two lines per request, Tomcat one.
- "Small heap" is `-Xmx128m -XX:+UseSerialGC`. The AOT cache was recorded by one start without requests, as the Spring Boot documentation describes.
- Memory is the proportional set size from Linux, which counts a library used by several processes only in part. The resident size of Blood Boot was 5.3 MB in a separate run.
- The images are the binary on `distroless/cc` and the jar on `distroless/java25`, compressed with gzip. They were built by hand, not by the script.

## What this does not show

- Spring Boot is mature, and its libraries are tested by many companies. Blood Boot is at the feasibility stage, and Blood calls its TLS and cryptography unaudited.
- The Spring Boot app is small and has no Spring Security, Actuator or Flyway. We did not try a GraalVM native image, which also starts quickly and needs less memory, nor WebFlux or other tuning.
- One small API on one machine. In a real app, the queries often cost more than either framework.
- We know Blood Boot better than Spring Boot. If the Spring Boot app can be made faster with ordinary settings, please open an issue.

## Run it

Needs [Blood](../toolchain/README.md), Maven, Java 21, `psql` and an empty database. `--measure` takes about ten minutes, and needs Linux, Java 25 and `wrk`.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/spring-boot/compare.py .blood-toolchain/blood
python3 experiments/spring-boot/compare.py .blood-toolchain/blood --measure
```
