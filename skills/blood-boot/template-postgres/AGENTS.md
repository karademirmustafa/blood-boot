# Agent guide

An HTTP API in Blood with Blood Boot. Everything is in `app/`. This page and the files you change are usually enough, so look up only what is missing here.

| File | Contents |
|---|---|
| `app/api.blood` | The resources with their paths, and the list of migrations |
| `app/notes.blood`, one per resource | Types and rules, routes (`service Notes`), SQL (`layer Notes.Live`), table |
| `app/notes_tests.blood`, one per resource | Its tests, with real requests and a schema of its own |
| `app/main.blood` | Settings, and the order of the layers in `worker` |
| `app/database.blood` | The connection. `app/database_tests.blood` opens the one of the tests |

## Commands

```sh
boot add Shelf shelves name:text:unique                                  # new table with API, migration and tests
boot add Book books title:text:max=80 shelf:shelves pages:int:optional   # with a link to a shelf
boot extend books state:text:default=new                                 # new fields that clients may set
blood check && blood lint && blood test                                  # after each change, needs TEST_DATABASE_URL
boot dev                                                                 # while you work: builds, migrates and restarts after each save, token `dev`, needs DATABASE_URL
blood build app.main -o server                                           # ./server migrate, then ./server
```

`boot add --help` lists the marks. What it writes is tested: each user sees only their own rows, a wrong field answers 422 with its `pointer`, a second `:unique` value 409, a linked row that is missing 404, and deleting a row that others link to 409. Read only what you change.

## Answers

| Status | In the operation |
|---|---|
| 401 | `let owner = boot.auth.user(auth)?`, and put `owner = $owner` in every query |
| 404 | `boot.data.found(try sql"...".query_opt<Note>())?` for a row, or `fail std.NotFound {}` |
| 422 | `boot.data.checked(input)?` for the rules on the fields of the type. For others: `let wrong = boot.data.Problems.new()`, `wrong.check("end", start < end, "must be after start")`, `wrong.done()?` |
| 409 and others | `fail http.Answered { answer: http.problem(409, "The note is locked") }` |
| 500, 503 | `boot.data.stored(try ...)?` around all other SQL |

List each failure after `fails`, in the service and in the layer: `boot.auth.Denied, std.NotFound, http.Answered, boot.data.Database`.

## Change by hand

- Route: `@http.post(path: "/{id}/lock", body_plan: .Worker)` with `@http.headers(auth: "Authorization")`, and `@http.body(input)` for a body. Without `body_plan: .Worker` the server does not start, and the tests do not notice.
- Query: `@http.query_params(after, locked)` with `locked: Option<bool>`. A parameter that is missing is `.None`, so `${locked ?? false}` works in SQL.
- Column: add a migration with the next number to `app/api.blood`, and never change an old one. Write `SET LOCAL lock_timeout = '500ms'; ALTER TABLE notes ADD COLUMN locked BOOLEAN NOT NULL DEFAULT false`. Add it to each `SELECT` and `RETURNING`.
- Several statements that belong together go into a function of their own, called with `boot.data.found(try take_text(...))?`. An error undoes all of them. `.None` does not, so return it only before the first write:

```blood
/// Moves the text of `from` into `id`. The caller has refused equal numbers.
fn take_text(owner: str, id: i64, from: i64) -> Option<Note> needs { sql.Db } fails { sql.Error } {
    sql.tx_write(|mut tx: sql.Tx| -> Option<Note> {
        let .Some(note) = tx.query_opt<Note>(sql"SELECT id, text FROM notes WHERE id = $from AND owner = $owner FOR UPDATE")? else { return .None }
        let .Some(changed) = tx.returning_opt<Note>(sql"UPDATE notes SET text = ${note.text} WHERE id = $id AND owner = $owner RETURNING id, text")? else { return .None }
        let _ = tx.exec(sql"DELETE FROM notes WHERE id = $from AND owner = $owner")?
        .Some(changed)
    })?
}
```

## Blood

- `if row is .Some(note) { ... }`, and `match move row { .Some(note) => note, .None => fail std.NotFound {} }` to take the value out.
- A value is used up when it goes into a struct or a call that keeps it. Write `.clone()` for the first of two uses.
- `r#"..."#` ends at the first `"#`. Write text with `"#/field"` as a normal string.
- `dbg(x)` prints only in a test that fails.
- Look up one name with `blood show boot.data.checked`, a group with `blood map --sig 'boot.data.*'`, and search `blood guide http` with `grep`. Their whole output is long.
