# Cached values in Redis

`boot.redis` keeps the values of [`boot.cache`](../../packages/cache/cache.blood) in Redis 6 or newer, so that several instances share them. It is a package of its own. An app that does not name it gets no Redis client.

The calls `cached` and `forget` are the same for every layer. `main` chooses one:

| Layer | A lookup asks | A write in another instance shows |
|---|---|---|
| `boot.cache.Memory.Live(memory)` | The memory, then the database | When the time of `memory` is over |
| `boot.redis.Redis.Live(shared)` | Redis, then the database | At once |
| `boot.redis.Redis.Near(shared, memory)` inside `listening` | The memory, then Redis, then the database | After about 20 ms |

The [skill](../../skills/blood-boot/references/cache.md#several-instances) has the steps for a project.

## Measured

Reads by ID from `template-postgres` with 4 threads, 10,000 notes of about 30 characters and 16 connections. App, PostgreSQL 16, Redis 7 and `wrk` shared one Linux machine with 4 cores. Median of three runs of 3 seconds each:

| Layer | Requests per second | Median latency | 99th percentile |
|---|---:|---:|---:|
| None | 38,686 | 0.38 ms | 1.10 ms |
| Redis | 34,601 | 0.42 ms | 1.33 ms |
| Memory, then Redis | 75,335 | 0.13 ms | 0.56 ms |
| Memory | 72,601 | 0.13 ms | 0.49 ms |

**Redis alone did not make this query faster.** PostgreSQL finds one row by its key about as fast as Redis does. Use it alone for queries that take longer, and the memory in front for values that are read often.

With two instances, one under 68,000 requests per second:

- A write in one showed in the other after 18 ms in the median and 19.9 ms at most, in 140 writes.
- Redis was stopped for about 2.5 seconds. Every request was answered, and a write took 1.8 ms.
- Redis came back with the old value from its file. Both instances showed the new one 0.2 seconds later.
- An idle instance used 1 to 2 % of one core, which includes asking Redis for messages 50 times a second.

## How it works

- `forget` puts a mark that was never used before in the place of the value. A lookup remembers what it saw, and its result is stored only if that is still there. So a slow reader cannot bring an old value back after a write.
- `forget` also publishes the key. `listening` drops it from the memory of each instance. After a lost connection, the memory starts empty, because messages may be missing.
- After a failure, lookups go straight to the database for one second. Then one thread tries Redis again, and the others do not wait for it. What was to be forgotten meanwhile, up to 10,000 writes, is forgotten before Redis is used again. The log says when Redis starts to fail and when it works again.
- `shared.measured(meter.registry)?` shows `cache_redis_hits_total`, `cache_redis_misses_total` and `cache_redis_failures_total`.

## Limits

- **A write while Redis cannot be reached** is sent when this instance reaches it again. Until then, an instance that does reach Redis still finds the old value there. If this instance stops or crashes first, or has more than 10,000 such writes, the old value stays for at most the seconds given to `open`.
- Without `listening`, only the next request of that instance sends it.
- Give Redis an eviction policy such as `allkeys-lru`. A full Redis without one still forgets values but takes no new ones.
- The first failure can hold each thread for up to 250 ms, or for a second if it has to connect.
- Without the memory in front, threads that miss the same value at the same time each run the query.
- One server, with or without TLS. Redis Cluster and Sentinel are not supported. TLS to Redis was not tested.
- Anyone who can write to this Redis can change what the app answers. Keep it private and give it a password.

## Tests

```sh
REDIS_URL=redis://127.0.0.1:6379/0 .blood-toolchain/blood test providers/redis
```

Without `REDIS_URL`, the tests that need Redis are skipped.
