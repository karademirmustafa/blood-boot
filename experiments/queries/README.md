# Queries that the compiler checks

Java has QueryDSL and jOOQ for conditions whose column and value must fit together. Blood's `sql` package has typed columns too, but its comparisons take any value: `sql.eq(Task.c().minutes, "long")` compiles. `boot.query` adds the missing check and stays close to SQL.

[tasks.blood](app/tasks.blood) filters, sorts, joins and updates two tables:

```blood
let task = Task.c()
let only = sql.where_all([
    sql.opt(title, |t| boot.query.eq(task.title, t)),
    sql.opt(longer_than, |m| boot.query.gt(task.minutes, m)),
])
sql"SELECT ${Task.cols()} FROM ${Task.table()} $only ORDER BY ${boot.query.asc(task.id)}".query_as<Task>()?
```

`Task` is a struct with `@derive(sql.Table)`. A filter that is `.None` is left out.

## Check it

From the repository root, with the [pinned toolchain](../toolchain/README.md). `--measure` adds the timings.

```sh
python3 experiments/queries/verify.py .blood-toolchain/blood
```

The compiler refuses a value of another type, a column that does not exist, `.None` for a column without NULL, and a join of an id and a text. It does not read the SQL around these parts. Columns written as text, such as those of `Line`, are only checked when a test runs the query.

The compiler cannot see the migrations either. `boot.query.has_columns(Task.table(), Task.cols())` in a test fails if the database lacks one of the columns. It does not compare types.

## What it costs

Microseconds per query on SQLite in memory, without HTTP. Median of five rounds of 100,000 queries on 2027-01-02, with the range, on a 4 vCPU Linux VM:

| Query | Plain SQL | Typed columns |
|---|---|---|
| One row, two conditions | 7.5 (7.4 to 7.5) | 8.2 (8.1 to 8.3) |
| List with two filters and an order | 6.5 (6.4 to 6.6) | 8.2 (8.2 to 8.3) |
| One row with `one_of` | Not measured | 12.9 (12.7 to 13.0) |

Both build their text when they run, and typed columns add more pieces. Use plain SQL for a fixed query that runs very often, and typed columns where conditions vary or a renamed column must not go unnoticed. Both work in one project, and in one query.

Blood prepares most queries once and keeps them. It prepares a query with `one_of` each time, because its length varies, and does the same with `sql.ident("owner")`.

## Limits

- Conditions name the table, so they do not work with an alias. Write a self-join with Blood's `Col.of`, or in plain SQL.
- `same` refuses a link that can be missing, such as an `Option<i64>` to an `i64`. Write that join in plain SQL.
- `.None` looks for NULL in `eq` and `ne` only. In `one_of` and `gt` it matches nothing, as in SQL.
- `asc` and `desc` leave the place of NULL to the database: in `asc`, SQLite puts it first and PostgreSQL last. Use `sql.asc` or `sql.desc` where that matters. Blood's own `sql.desc` adds `NULLS LAST`, and then PostgreSQL 16 planned to sort a whole table of 100,000 rows in our trial instead of reading the last 100 from the index.
- These queries are tested on SQLite. On PostgreSQL only the text of the conditions is tested.
