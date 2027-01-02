# Change a table while both versions serve

During a release, the old and the new version use the same table for a while. A new required column then breaks the old version, which does not know it. This trial adds one to the [template for PostgreSQL](../../skills/blood-boot/SKILL.md) in both ways, with clients that write and read without a pause.

| How | Old version | Slowest request |
|---|---|---|
| All at once | 505 of 866 writes answered 409 | 0.58 s |
| In steps | No failed request | 0.50 s, waiting for a lock |

One run with 200,000 rows and 4 clients per version on Linux.

## The steps

1. **Migration:** add the column without `NOT NULL`.
2. **Release:** a version that always writes the column, and reads an empty one as a default: `COALESCE(priority, 0)`. Wait until no older version runs.
3. **Migrations:** require the column, each step as its own migration:
   1. `UPDATE` the old rows. This must come first: the next step also refuses changes to a row that is still empty.
   2. `ADD CONSTRAINT ... CHECK (priority IS NOT NULL) NOT VALID`, which checks only what is written from now on.
   3. `VALIDATE CONSTRAINT`, which reads the table while others write.
   4. `ALTER COLUMN priority SET NOT NULL`. From PostgreSQL 12 on, it relies on the valid check and does not read the table again.
   5. `DROP CONSTRAINT`.
4. **Release:** a version that reads the column without a default.

[schema_change.blood](../../tools/trials/schema_change.blood) has the exact statements.

If every old row can have the same value, `ADD COLUMN ... NOT NULL DEFAULT 0` does it in one step: the old version gets the default, and PostgreSQL 11 and newer do not rewrite the table for a constant.

## Waiting for a lock

`ALTER TABLE` waits for every open transaction that used the table, and all later requests wait behind it. So each of them, except `VALIDATE`, starts with `SET LOCAL lock_timeout = '500ms'`. If one gives up, it changes nothing, and `migrate` ends with exit code 1. The migrations before it stay, and the next `migrate` continues there. The trial holds a transaction open to check that.

PostgreSQL's own cleanup, autovacuum, can hold a change up in the same way. Then try again later. The trial turns it off for its table, to give the same result each time.

## Limits

- Once the column is required, you cannot go back to the version from before step 2.
- The `UPDATE` in one piece locks all old rows until it ends. For a large table that is changed a lot, update in batches before the other migrations of step 3.
- Name the columns in every query, as the template does. We did not test `SELECT *`, whose result changes with the table.
- 200,000 rows are too few to show what `NOT VALID` and `VALIDATE` save. That part follows the [PostgreSQL documentation](https://www.postgresql.org/docs/current/sql-altertable.html#SQL-ALTERTABLE-NOTES).
- We did not test renaming or removing a column.

## Run it

Needs `psql` and a database that it may empty: the trial drops the tables `notes` and `schema_migrations`.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
(cd tools/trials && PATH=$PWD/../../.blood-toolchain:$PATH blood run -- schema-change)
```
