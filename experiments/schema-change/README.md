# Change a table while both versions serve

During a release, the old and the new version use the same table for a while. A new required column then breaks the old version, which does not know it. This trial adds one to the [template for PostgreSQL](../../skills/blood-boot/SKILL.md) in both ways, with clients that write and read without a pause.

| How | Old version | Slowest write and reads |
|---|---|---|
| All at once | About 600 of 1,000 writes answered 409 | 0.58 s |
| In steps | No failed request | 0.51 s, of which 0.5 s waiting for a lock |

One run with 200,000 rows and 4 clients per version on Linux.

## The steps

1. **Migration:** add the column without `NOT NULL`.
2. **Release:** a version that always writes the column, and reads an empty one as a default: `COALESCE(priority, 0)`. Wait until no older version runs.
3. **Migrations:** require the column, each step as its own migration:
   1. `ADD CONSTRAINT ... CHECK (priority IS NOT NULL) NOT VALID`, which checks only new rows.
   2. `UPDATE` the old rows.
   3. `VALIDATE CONSTRAINT`, which reads the table while others write.
   4. `ALTER COLUMN priority SET NOT NULL`. From PostgreSQL 12 on, it relies on the valid check and does not read the table again.
   5. `DROP CONSTRAINT`.
4. **Release:** a version that reads the column without a default.

[verify.py](verify.py) has the exact statements.

If every old row can have the same value, `ADD COLUMN ... NOT NULL DEFAULT 0` does it in one step: the old version gets the default, and PostgreSQL 11 and newer do not rewrite the table for a constant.

## Waiting for a lock

`ALTER TABLE` waits for every open transaction that used the table, and all later requests wait behind it. So each of these migrations starts with `SET LOCAL lock_timeout = '500ms'`. If it gives up, `migrate` ends with exit code 1, changes nothing, and can run again. The script holds a transaction open to check that.

## Limits

- Once the column is required, you cannot go back to the version from before step 2.
- The `UPDATE` in one piece locks all old rows until it ends. For a large table that is changed a lot, update in batches outside the migrations.
- Name the columns in every query, as the template does. We did not test `SELECT *`, whose result changes with the table.
- We did not test renaming or removing a column.

## Run it

Needs `psql` and a database that it may empty: the script drops the tables `notes` and `schema_migrations`.

```sh
export DATABASE_URL='postgres://user:password@127.0.0.1:5432/demo?sslmode=disable'
python3 experiments/schema-change/verify.py .blood-toolchain/blood
```
