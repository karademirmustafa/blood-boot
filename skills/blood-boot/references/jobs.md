# Run work at fixed times

`boot.jobs` runs scheduled work in one of several instances. It needs PostgreSQL 14 or newer, and is not part of `template-postgres`:

1. Add `boot.jobs` to `app/package.blood` like `boot.data`, with the path `packages/jobs` and `caps: [.Clock, .Process]`, and `Dep { name: "schedule", source: .Blood, caps: [.Clock] }`. Remove the grant for `["http", "schedule"]` from `workspace.blood`. Run `blood pkg lock`.
2. Add a migration with `up: boot.jobs.TABLE`.
3. Write the work as `fn clean_up(tx: sql.Tx) needs { sql.Db } fails { sql.Error }`, and do everything through `tx`. That part is saved exactly once. Emails and calls to other services can happen twice, so give them an ID that the other side recognizes.
4. In `main`, accept `jobs` as a command, and add `schedule.CronError` to what `main` fails with. Put this after `defer pool.close()`:

   ```blood
   if args == ["jobs"] {
       let nightly = schedule.CronSchedule.parse("0 3 * * *")?
       provide { sql.pg.Pooled(pool), boot.data.Logged } {
           boot.jobs.until_stopped(|| {
               boot.jobs.run_due("clean_up", |ran| nightly.next_after_utc(ran), |tx| try clean_up(tx))
           })?
       }
       return
   }
   ```

Times are in UTC. Run `server jobs` as processes of their own, two or more, next to those that serve. A job that fails is logged and tried again after 60 seconds. Read the [limits](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/scheduled-jobs#limits) before a job runs for more than a few minutes.
