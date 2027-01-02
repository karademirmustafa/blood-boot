# Resources

This continues [Add a resource](../SKILL.md#add-a-resource).

Mark a field to let requests filter or sort the list by it, or both:

```sh
boot add Task tasks title:text:sort done:bool:filter minutes:int:filter:sort
```

`GET /tasks?done=true&sort=-minutes` then lists the longest finished ones first, 100 at a time. Pass the last `id` as `after` with the same filters to get the next ones. Another name in `sort` answers 422, and 404 means that the row `after` is gone, so start again. Each mark except a `bool` filter adds an index, which every write has to update, so mark only what the app needs. Lists on SQLite become [slow](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/queries#lists-that-a-request-can-sort) with many thousand rows per user if they sort and filter at once.

The same place takes the rules of a field:

```sh
boot add Book books title:text:max=80 isbn:text:unique pages:int:min=1:max=9999 shelf:shelves:optional
```

`max` is the most characters of a text or the largest number, `min` the smallest number. A text takes only `min=1`, which it always has. Without `max`, a text holds up to 200 characters. A value that breaks a rule answers 422 with the name of its field. `unique` lets a value occur once per user, or once in a table that all users share, and a second one answers 409. Upper and lower case count as different. An `optional` field can be left out or `null`, its type in the code is an `Option`, and a list cannot sort by it. Each `unique` field adds an index, like the marks above.

If all users share the rows, name the role that may change them:

```sh
boot add Category categories name:text:sort --writers admin
```

Everyone who is signed in then reads the table, and a change by anyone but an `admin` answers 403. Start the app with `API_ROLES=ada=admin`, or nobody can change it. Tables of one user can link to a shared one, but not the other way round. A shared row that somebody links to cannot be deleted.

Add a field later, also when you changed the files since. Commit first:

```sh
boot extend tasks due:int:optional status:text:default=open:max=20
```

It adds a migration to the file of the resource, and the field to the types, the rules, every query in `app/` that returns the type, and the tests. Rows that exist need a value, so a field is `optional` or has a `default`, which a request without the field gets too. That includes a `PUT` from a client that does not know the field yet. An older version of the app can keep serving while the new one starts. On PostgreSQL, the migration waits at most half a second for other transactions on the table. If `migrate` ends with an error because of that, run it again. Links, `filter`, `sort` and `unique` you add by hand.

`boot extend` only changes statements that still have the form of `boot add`, with another alias, condition or order. If it finds another one, such as `SELECT *` or an upsert, it names it and changes nothing. Statements of your own that write the table outside of an operation with the input type stay as they are, so check those.

When you have a resource of your own, commit, then remove the sample of the template before you release it:

```sh
boot remove notes
```

It removes any resource as `boot add` writes it, with its file and its tests, also if you changed them since. It changes nothing if another table links to it, if another file uses a name from its file, or if it is the only one, and then says where. A project from before the template had `app/api.blood` may have the notes in `app/main.blood`. Remove them there by hand. A database that already ran the migration keeps the table. Leave the numbers of the other migrations as they are.

`boot add` refuses names and projects that it can see do not fit, and then changes nothing. If `blood check` then does not know a part of `boot.data` or `boot.query`, your modules are older than your `boot`: change `tag` in `app/package.blood` if there is one, then run `blood pkg update`. Commit first, so that you can undo the rest. Text is trimmed and must not be empty. The result is ordinary code: read it, then change the rules to what the user asked for. The migration and the test fit the database of the template you started from. If `Api.Live` needs a service of yours whose layer is not called `<service>.Live`, correct that name in the new test. If a linked table has rules of its own, such as a `CHECK`, correct its rows there too.
