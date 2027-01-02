# Let a caller repeat a request

After a timeout the caller does not know whether an order was placed. With a key of its own in `Idempotency-Key`, the caller can send the request again. Add `boot.data.REPEATS` as a migration, take the header with `@http.headers(auth: "Authorization", key: "Idempotency-Key")`, and do all the work in one transaction:

```blood
fn place(owner: str, key: Option<str>, input: Order.Input) -> Order needs { sql.Db, std.sys.Clock } fails { sql.Error, boot.data.KeyReused } {
    let once = boot.data.Once.new("place", owner, key, input)
    sql.tx_write(|mut tx: sql.Tx| -> Order {
        if once.earlier<Order>(mut tx)? is .Some(order) { return order }
        let order = tx.returning_one<Order>(sql"INSERT INTO orders(owner, item) VALUES($owner, ${input.item}) RETURNING id, item")?
        once.done(mut tx, order)?
    })?
}
```

A repeat gets the first answer for a day, and waits if the first request still runs. The same key with other input gets 422. Failures are not kept. What happens outside the database, such as an email, is not covered. Each write with a key takes about 1 ms longer and keeps its answer in the database. That row goes some time after the day, when other keys arrive, so keep answers small, and do not save in them what must be deleted on time. After a release that changes the type of the answer, a repeat from before gets 500. A `std.Redacted` in the input always looks the same, so a changed one is not noticed. Use no key for an operation that sets a password: setting it twice does no harm. Turn the failures into answers as in [etag.md](etag.md), with `boot.data.KeyReused` in place of `boot.web.Changed`.
