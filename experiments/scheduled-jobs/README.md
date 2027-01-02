# Work in the background, on several instances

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

## Work that waits in a queue

Other work starts because of a request, such as a mail after an order. `boot.jobs.put` notes it in the transaction that saves the order, so there is never a mail without an order, or an order without its mail. `work_next` does it later, in any instance:

| Case | What happened |
|---|---|
| The order is not saved | No mail |
| 3,000 mails, then 1 or 4 instances | Each mail once, 1,000 to 1,300 and 2,700 to 3,200 per second |
| The working instance is killed | Nothing of its try was saved. Another instance sent the mail 30 seconds after the first start. |
| The working instance receives SIGTERM | It finished the mail and ended with exit code 0 |
| The work fails after its next try was due, while other instances look for it | One try. The next one came 30 seconds after the failure. |
| The work always fails | 8 tries, then it stays in the table with its last error, and `again` starts it over |

The speed is that of a machine with 4 processors that also runs PostgreSQL 16, and the work is one `INSERT`. With 100,000 mails due and as many for later, 4 instances did 2,500 to 3,300 per second. One other piece of work that ran all the time halved that within 20 seconds, to 1,100: PostgreSQL cannot remove finished rows while an older transaction is open. So keep work in the queue short. An instance that found nothing looks again after a second, so an idle queue starts work up to a second late.

## Run it

Needs the [pinned toolchain](../toolchain/README.md), `psql` and an empty database.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/scheduled-jobs/verify.py .blood-toolchain/blood
```

The test does not wait for the hour. It replaces the clock of the database it gets, so never give it one that you use.

## How it works

Each instance reads the row of the job once a second. When the time has come, it opens a transaction and locks the row with `FOR UPDATE SKIP LOCKED`. The others skip a locked row. The work and the new time of the last run are saved in the same transaction, so there is never one without the other. When the job fails, its work is undone first and the wait is saved before the row is free again. The clock is that of the database, so the clocks of the instances do not matter.

The queue works alike, with one difference: an instance first counts the try and sets the time of the next one, and only then starts the work in a second transaction. So work that kills its process also ends after 8 tries.

The times come from `schedule.CronSchedule` of Blood. `run_due` takes a function instead of a cron expression, so that `|ran| .Some(ran + 300_000_000_000)` works too: five minutes after the last run.

## Limits

- Only what the job writes through its transaction happens exactly once. An email or a call to another service can happen twice, when an instance dies between that and the end. Give the other side an ID that it can recognize.
- The transaction stays open while the job runs. Keep it to minutes, because it holds a connection and keeps PostgreSQL from cleaning up old rows.
- A killed process is noticed within about a second. A machine that disappears without closing its connections is noticed only by TCP keepalive, which takes two hours by default on Linux. Set `tcp_keepalives_idle`, `tcp_keepalives_interval` and `tcp_keepalives_count` in PostgreSQL if that is too long. This was not tested.
- The queue keeps the order only roughly: several instances work side by side, and failed work comes back later. All kinds of work share one queue, so many slow ones hold up the others.
- During a release, an old instance can get a kind of work that only the new one knows. Let it fail, then it is tried again 30 seconds later.
- Work in the queue that was given up stays until somebody deletes it or calls `again`. `boot.jobs.given_up()` lists it. The log shows it too, unless the work killed its process at the last try.
- The jobs of one process run one after another. Another process can take the next one meanwhile.
- A job that kills its process or loses its connection is started again at once, without the wait of 60 seconds.
- After SIGTERM, all jobs that are due in the current pass still run. Give the process more time to stop than they take together.
- PgBouncer was not tested.
- Times are in UTC. `CronSchedule.next_after_with_offset` knows time zones, but we have not tried it.
- PostgreSQL 14 or newer, because older versions cannot notice a dead client during a statement. Windows servers cannot either, and refuse the setting. SQLite does not work.
