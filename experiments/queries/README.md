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

The compiler cannot see the migrations either. `boot.query.exists(Task.table(), Task.cols())` in a test fails if the database lacks one of the columns. It does not compare types.

## What it costs

Microseconds per query on SQLite in memory, without HTTP. Median of five rounds of 100,000 queries on 2027-01-02, with the range, on a 4 vCPU Linux VM:

| Query | Plain SQL | Typed columns |
|---|---|---|
| One row, two conditions | 7.5 (7.4 to 9.1) | 8.4 (8.2 to 8.8) |
| List with two filters and an order | 6.6 (6.6 to 6.8) | 8.3 (8.2 to 9.0) |

The app builds the text of the query each time, while plain SQL is fixed when it is compiled. The database still prepares each form only once. Use plain SQL for a fixed query that runs very often, and typed columns where conditions vary or a renamed column must not go unnoticed. Both work in one project, and in one query.

Do not use `sql.ident("owner")` in a condition that runs often. Blood treats such a query as new each time. In a trial by hand, one row took 14 µs that way.

These queries are tested on SQLite. On PostgreSQL only the text of the conditions is tested.
