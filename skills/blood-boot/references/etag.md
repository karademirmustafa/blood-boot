# Notice changes of others

Two people open the same note, and the second one to save overwrites the first without knowing. Two parts prevent that, and neither is in the templates.

`boot.web.Tagged`, directly after `GuardUnlessPublic`, gives each successful answer to a GET an `ETag`. Whoever sends it back as `If-None-Match` gets 304 without a body while nothing has changed. That saves transfer, not work: the query runs all the same. A browser may then keep these answers, but asks each time. `Cache-Control` changes from `no-store` to `private, no-cache`, so leave `Tagged` out if nothing may stay on the device.

For an update, take the header with `@http.headers(auth: "Authorization", if_match: "If-Match")` and add `if_match: Option<str>` and the failure `boot.web.Changed` to `update`, in the service and in the layer. Compare in the transaction that writes, and lock the row:

```blood
fn replace(owner: str, if_match: Option<str>, id: i64, text: str) -> Option<Note> needs { sql.Db } fails { sql.Error, boot.web.Changed } {
    sql.tx_write(|mut tx: sql.Tx| -> Option<Note> {
        let .Some(old) = tx.query_opt<Note>(sql"SELECT id, text FROM notes WHERE id = $id AND owner = $owner FOR UPDATE")? else { return .None }
        boot.web.unchanged(if_match, old)?
        .Some(tx.returning_one<Note>(sql"UPDATE notes SET text = $text WHERE id = $id RETURNING id, text")?)
    })?
}
```

Leave out `FOR UPDATE` on SQLite, where `tx_write` lets only one in at a time. `old` must be exactly what GET answers, with all its fields. `update` then calls it:

```blood
let saved: Result<Option<Note>, sql.Error> = try { .Ok(replace(owner, if_match, id, text)?) } catch {
    boot.web.Changed {} => fail boot.web.Changed {},
    error => .Err(error),
}
boot.data.found(move saved)?
```

The caller reads the note, sends its `ETag` as `If-Match`, and gets 412 if someone was faster. They read it again and decide. A list has an `ETag` too, but only the one of a single resource fits `If-Match`. Without the header, every caller passes. Do the same in `delete` if nobody may delete what they have not seen.
