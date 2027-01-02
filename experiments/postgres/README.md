# Two instances, one PostgreSQL

Several copies of one app serve the same data, and a failed transfer leaves no trace. The [app](app/main.blood) moves money between two accounts. It uses `boot.web`, `boot.data` and `boot.describe` without the login module, and the official `sql.pg` driver.

**Result** · All checks in [verify.py](verify.py) pass on PostgreSQL 16 with two instances:

- A transfer through one instance is visible at the other.
- An overdraft (409) and a missing account (404) both fail after the first update. The balances stay as they were.
- 400 transfers in both directions, sent by 16 clients, all succeed and add up.
- A transfer with an `Idempotency-Key` moves the money once, even if it arrives eight times at both instances at the same moment. The same key with another amount answers 422.
- While one transfer waits for a locked row, the same instance answers all other requests. While 20 wait, more than it has threads, it still answers every health check. After more than 5 seconds of that, the requests in line answer 503.
- A request that takes longer than its limit answers 503, its transaction is undone, and its thread goes on with the next one.
- One instance keeps working after the other is killed.
- An instance that receives SIGTERM finishes a transfer that waits for the database, then exits with code 0.
- Replacing an instance under load loses no request, if the old one has nothing left to read when it stops.

## Replace an instance

1. Start the new instance and send new requests to it.
2. Wait longer than your slowest request takes, so that the old instance has read every request it was sent.
3. Stop the old instance with SIGTERM.

Without the first two steps a stop loses requests. We measured that separately with ten stops, each under 16 clients that open a connection per request: 16,574 requests succeeded, and 143 connections were accepted by the system and then reset. After each stop, every client was also refused once. A client that keeps its connection open can find it closed.

In Kubernetes, a [`preStop` sleep](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) can provide the wait. It counts towards the termination grace period, so raise that too. [Another experiment](../kubernetes/README.md) tests it.

## Threads

Each instance handles 10 requests at once by default, as many as the pool has connections. Set `THREADS` to change that. One more thread holds all connections and passes the requests on, so a slow one delays others only when each thread has one. Up to 1,024 requests run or wait, and more answer 503.

Once requests have waited without a break for 5 seconds, a thread that gets to one older than 2 seconds answers 503, because a longer line would only make every answer late. That needs a free thread: if all of them hang, nobody answers. We sent 200 requests per second for 24 seconds to the [greeting service](../service-call/README.md) with 4 threads while the other service took 40 ms, which is twice what it can handle:

| | Answers per second, last 6 seconds | Median | p99 | Slowest `/healthz` |
|---|---|---|---|---|
| Only the limit of 1,024 | 97 | 10.7 s | 10.7 s | 25 ms |
| With the limit of time | 96 | 2.0 s | 2.0 s | 15 ms |

For reads without overload, we saw no difference. `serve_checked` logs how many requests it refused.

| Threads | Reads per second | p99 |
|---|---|---|
| 1 | 15,783 (15,553 to 15,827) | 2.3 ms |
| 2 | 34,689 (33,079 to 34,761) | 1.6 ms |
| 4 | 76,585 (68,181 to 77,113) | 0.9 ms |
| 10 | 49,711 (47,827 to 53,085) | 1.3 ms |
| 16 | 42,803 (41,705 to 43,848) | 1.7 ms |

Median and range of three runs on a 4 vCPU Linux machine, which also ran PostgreSQL and the load. Each run was `wrk -t1 -c32 -d3s --latency http://127.0.0.1:8080/accounts/1`. One thread per core is fastest when every query is as short as this one, but then a few slow queries hold up all others that need the database. Measure your own.

## Cost of a key

| Transfer | Median | p99 |
|---|---|---|
| Without a key | 1.1 to 1.4 ms | 2.5 to 3.3 ms |
| With a new key | 2.1 to 2.7 ms | 4.1 to 5.0 ms |
| Repeated | 1.3 ms | 2.6 to 3.0 ms |

Three runs of 3,000 requests each, one at a time over one connection, on the machine above. Each new key also removes up to 100 that are older than a day. With 200,000 of them to remove, the median was 4.9 ms until they were gone.

## Time limit

`REQUEST_MS` ends a request that takes longer, 30 seconds by default, also while it waits for the database. Each thread then needs a second one, which mostly sleeps. In three runs in turn, `wrk -t1 -c32 -d3s` with 4 threads read 53,588 to 56,443 accounts per second without the limit and 48,090 to 53,220 with it. We also ended 1,781 of 7,952 requests to the [greeting service](../service-call/README.md) close to the moment of their answer. None of the others was ended by mistake.

## For agents

The app's `describe` command prints the API as JSON and needs no database:

```json
{"operation":"get_account","method":"GET","path":"/accounts/{id}","status":200,
 "inputs":[{"name":"id","location":"path","type":"i64","required":true}],
 "output":"Account","errors":["Database","NotFound"]}
```

The compiler derives it from the service, so it cannot fall behind the code. Add the namespace to see the fields of a type: `blood show app.Transfer`. The JSON does not give the status code of each error yet, and [other limits](../../packages/README.md) apply.

## Run it

Needs Blood from [tools/install-blood.sh](../../tools/install-blood.sh), `psql` and an empty database.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/postgres/verify.py .blood-toolchain/blood
```

## Limits

- Passwords and TLS go through AWS-LC, which the compiler downloads and checks against a fixed hash. Blood describes its bindings to it as unaudited.
- `sslmode=disable` is for a local database only. Use `sslmode=verify-full` elsewhere. [tools/trials](../../tools/trials/postgres.blood) tests TLS with the template of the [skill](../../skills/blood-boot/SKILL.md), not with this app.
- PostgreSQL may go on with a query whose request has ended. Add `&options=-c%20client_connection_check_interval%3D1000` to the database address to end it within about a second. The template of the skill has a limit of 10 seconds. After SIGTERM, requests have 15 seconds to answer. The process then still waits for queries that run.
- The driver keeps up to 10 connections per instance, so more than 10 threads wait for each other.
- A connection lost during commit returns 503 although the transfer may be saved, so send an `Idempotency-Key` and repeat the request with the same one. This app has no login, so all callers share the keys: use random ones.
- The app has no login. Keep it on a private address.
- Run `migrate` once per release, before the new version starts. Each migration is saved completely or not at all, also if the process is killed. If several start at once, one works and the others wait for it. Blood's own `sql.migrate` only promises that for one process at a time, so use `boot.data.migrate`.
- We did not test a database restart with this app, only with the [template](../kubernetes/README.md).
