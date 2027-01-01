# Two instances, one PostgreSQL

Several copies of one app serve the same data, and a failed transfer leaves no trace. The [app](app/main.blood) moves money between two accounts. It uses `boot.web` and `boot.data` without the login module, and the official `sql.pg` driver.

**Result** · All checks in [verify.py](verify.py) pass on PostgreSQL 16 with two instances:

- A transfer through one instance is visible at the other.
- An overdraft (409) and a missing account (404) both fail after the first update. The balances stay as they were.
- 400 transfers in both directions, sent by 16 clients, all succeed and add up.
- One instance keeps working after the other is killed.

## Run it

Needs Blood from [tools/toolchain.py](../../tools/toolchain.py) and an empty database.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/postgres/verify.py .blood-toolchain/blood
```

## Limits

- Passwords and TLS go through AWS-LC, which the compiler downloads and checks against a fixed hash. Blood describes its bindings to it as unaudited.
- `sslmode=disable` is for a local database only. Use `sslmode=verify-full` elsewhere. We did not test TLS to PostgreSQL.
- Each instance handles one request at a time. While a query waits, that instance answers nothing else, not even `/healthz`. [Issue 37](https://github.com/karademirmustafa/blood-boot/issues/37) covers this.
- A connection lost during commit returns 503 although the transfer may be saved, so a retry can repeat it.
- The app has no login. Keep it on a private address.
- Upstream expects one migration at a time, so run `migrate` once per release and not from every instance.
- We did not test a database restart or measure speed here.
