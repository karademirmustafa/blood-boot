# One job, several instances

A job that runs at fixed times must not run once per instance, and must not stop when one instance does. `boot.jobs` lets every instance try, and a row in PostgreSQL decides which one works. [main.blood](app/main.blood) has all of it.

**Result** · All checks in [verify.py](verify.py) pass on PostgreSQL 16:

| Case | What happened |
|---|---|
| 20 due times on three instances | 20 runs, each started within about a second |
| The time is 0.4 seconds away | No run until it has come |
| The job is five hours late | One run, not five |
| Every database connection is cut | The next run started within about a second |
| The working instance is killed | Another one started over about a second later. Nothing of the first attempt was saved. |
| The working instance receives SIGTERM | It finished the job, saved it and ended with exit code 0 |
| The job fails, 10 times on three instances, half of them only at the commit | 10 lines in the log and nothing saved. No instance tried again after 59 seconds, and one did after 60. |

## Run it

Needs the [pinned toolchain](../toolchain/README.md), `psql` and an empty database.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/scheduled-jobs/verify.py .blood-toolchain/blood
```

The test does not wait for the hour. It replaces the clock of the database it gets, so never give it one that you use.

## How it works

Each instance reads the row of the job once a second. When the time has come, it opens a transaction and locks the row with `FOR UPDATE SKIP LOCKED`. The others skip a locked row. The work and the new time of the last run are saved in the same transaction, so there is never one without the other. When the job fails, its work is undone first and the wait is saved before the row is free again. The clock is that of the database, so the clocks of the instances do not matter.

The times come from `schedule.CronSchedule` of Blood. `run_due` takes a function instead of a cron expression, so that `|ran| .Some(ran + 300_000_000_000)` works too: five minutes after the last run.

## Limits

- Only what the job writes through its transaction happens exactly once. An email or a call to another service can happen twice, when an instance dies between that and the end. Give the other side an ID that it can recognize.
- The transaction stays open while the job runs. Keep it to minutes, because it holds a connection and keeps PostgreSQL from cleaning up old rows.
- A killed process is noticed within about a second. A machine that disappears without closing its connections is noticed only by TCP keepalive, which takes two hours by default on Linux. Set `tcp_keepalives_idle`, `tcp_keepalives_interval` and `tcp_keepalives_count` in PostgreSQL if that is too long. This was not tested.
- The jobs of one process run one after another. Another process can take the next one meanwhile.
- A job that kills its process or loses its connection is started again at once, without the wait of 60 seconds.
- After SIGTERM, all jobs that are due in the current pass still run. Give the process more time to stop than they take together.
- PgBouncer was not tested.
- Times are in UTC. `CronSchedule.next_after_with_offset` knows time zones, but we have not tried it.
- PostgreSQL 14 or newer, because older versions cannot notice a dead client during a statement. Windows servers cannot either, and refuse the setting. SQLite does not work.
