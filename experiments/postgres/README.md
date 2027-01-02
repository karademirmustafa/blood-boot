# Two instances, one PostgreSQL

Several copies of one app serve the same data, and a failed transfer leaves no trace. The [app](app/main.blood) moves money between two accounts. It uses `boot.web`, `boot.data` and `boot.describe` without the login module, and the official `sql.pg` driver.

**Result** · All checks in [verify.py](verify.py) pass on PostgreSQL 16 with two instances:

- A transfer through one instance is visible at the other.
- An overdraft (409) and a missing account (404) both fail after the first update. The balances stay as they were.
- 400 transfers in both directions, sent by 16 clients, all succeed and add up.
- While one transfer waits for a locked row, the same instance answers other requests.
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

Each instance serves on 4 threads by default. Set `THREADS` to change that. Each thread handles one request at a time and takes a connection from a shared pool.

| Threads | Reads per second | p99 |
|---|---|---|
| 1 | 13,730 (13,186 to 15,060) | 4.3 ms |
| 2 | 29,300 (28,317 to 30,745) | 2.2 ms |
| 4 | 56,993 (54,713 to 58,044) | 1.6 ms |
| 8 | 50,660 (48,861 to 55,584) | 2.0 ms |

Median and range of three runs on a 4 vCPU Linux machine, which also ran PostgreSQL and the load. Each run was `wrk -t1 -c32 -d3s --latency http://127.0.0.1:8080/accounts/1`. Start with one thread per core and measure your own queries.

## For agents

The app's `describe` command prints the API as JSON and needs no database:

```json
{"operation":"get_account","method":"GET","path":"/accounts/{id}","status":200,
 "inputs":[{"name":"id","location":"path","type":"i64","required":true}],
 "output":"Account","errors":["Database","NotFound"]}
```

The compiler derives it from the service, so it cannot fall behind the code. Add the namespace to see the fields of a type: `blood show app.Transfer`. The JSON does not give the status code of each error yet, and [other limits](../../packages/README.md) apply.

## Run it

Needs Blood from [tools/toolchain.py](../../tools/toolchain.py), `psql` and an empty database.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/postgres/verify.py .blood-toolchain/blood
```

## Limits

- Passwords and TLS go through AWS-LC, which the compiler downloads and checks against a fixed hash. Blood describes its bindings to it as unaudited.
- `sslmode=disable` is for a local database only. Use `sslmode=verify-full` elsewhere. [tools/test_tls.py](../../tools/test_tls.py) tests TLS with the template of the [skill](../../skills/blood-boot/SKILL.md), not with this app.
- Linux ties each connection to one thread. Other systems are untested. While a query waits, connections on that thread wait too, including one for `/healthz`, and a stop waits for the query. Add `&options=-c%20statement_timeout%3D5000` to the database address to end queries after 5 seconds with a 503.
- The driver keeps up to 10 connections per instance, so more than 10 threads wait for each other.
- A connection lost during commit returns 503 although the transfer may be saved, so a retry can repeat it.
- The app has no login. Keep it on a private address.
- Run `migrate` once per release and not from every instance. Each migration is saved completely or not at all, also if the process is killed. If several start at once, one succeeds and the others can stop with exit code 1. Running `migrate` again is then safe. This is what we saw with one pending migration. Blood itself only promises it for one process at a time.
- We did not test a database restart with this app, only with the [template](../kubernetes/README.md).
