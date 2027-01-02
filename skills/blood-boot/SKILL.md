---
name: blood-boot
description: Build, change, test or deploy an HTTP API in the Blood language with the Blood Boot modules (`boot.web`, `boot.auth`, `boot.data`). Use when a project depends on one of them, or when the user wants a backend, REST API or JSON service in Blood with token login, SQLite or PostgreSQL, health checks or migrations. Not for web pages.
---

# Blood Boot

Blood Boot is a set of small, independent modules on top of Blood's own `http` and `sql` packages. It is a preview: names can change, and only Blood 0.0.30 is supported.

| Module | Use it for |
|---|---|
| `boot.web` | `serve` with a clean stop, `serve_threads` for several requests at once, `serve_checked` and `Ready` for `/readyz`, which says whether the instance [should get requests](#deploy), `Tagged` and `unchanged` for [answers and updates with an `ETag`](#notice-changes-of-others), `Cors` for web pages on other origins, `Secured` for security headers, `Logged` for a log of each request, `Traced` for calls to other services, and `Health`, which answers `/healthz` |
| `boot.auth` | `Tokens` and `GuardUnlessPublic`: bearer tokens, checked before a handler runs, except for operations that are [open to everyone](#open-an-operation-to-everyone). `Provider`: tokens of an [identity provider](#accept-tokens-of-an-identity-provider). `user_with_role` and `Roles`: what only some users [may do](#allow-something-only-to-some-users). `Limited`: a limit of requests per user, see [Deploy](#deploy) |
| `boot.login` | [Sign-in for web pages](#sign-in-users-of-a-web-page) at an identity provider, with a session cookie |
| `boot.describe` | The API as an [OpenAPI document](#describe-the-api-as-openapi) for other languages and tools, or as short JSON |
| `boot.query` | SQL conditions whose column and value must fit together, for filters that vary, and lists that a request can sort. See this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/queries) |
| `boot.cache` | [Keep results](#keep-results-in-memory) of queries or calls that are read often and change seldom |
| `boot.settings` | [Settings from files](#settings-from-files) beside environment variables, and messages that name a wrong one |
| `boot.jobs` | [Scheduled work](#run-work-at-fixed-times) that runs once across instances, and [work after a request](#do-work-after-a-request), on PostgreSQL |
| `boot.otel` | Traces, logs and metrics for OpenTelemetry. See [Send traces](#send-traces-logs-and-metrics) |
| `boot.metrics` | Requests, errors and times by route for Prometheus. See [Deploy](#deploy) |
| `boot.data` | `stored`, `found` and `text`: database results and input as 404, 409, 422, 500 or 503. `checked`: the rules on the fields of a type, every wrong field in one 422. `Problems`: the same for rules in code. `Logged`: failed SQL in the log. `pending`, `plan` and `migrated`: what a migration would do, and no start without it |

## Before you write code

1. `blood -V` must work. If it does not, ask the user to install [Blood](https://github.com/anomalyco/blood). Do not pipe an installer into a shell yourself. If it prints another version than 0.0.30, run `blood toolchain install 0.0.30` once. Building needs Clang 16 or newer, or 18 or newer on arm64 (Apple Clang 17 or newer).
2. Do not guess Blood syntax. Run `blood guide` once, and `blood guide http` for routes. Search them instead of reading them whole.
3. Read signatures from the version the project uses, not from memory: `blood map --sig 'boot.*'` or `blood show boot.web.serve`. Before you change a definition, list what depends on it with `blood show --callers --all app.Note`.

4. `boot --help` must work too. It is one program without dependencies that starts projects and writes the usual code. If it is missing, download it next to `blood`:

   ```sh
   (
     set -e
     file="boot-$(uname -s)-$(uname -m).tar.gz"
     from=https://github.com/karademirmustafa/blood-boot/releases/download/v0.1.0-alpha.1
     cd "$(mktemp -d)"
     curl -fsSLO "$from/$file" -O "$from/SHA256SUMS"
     grep "$file" SHA256SUMS | shasum -a 256 -c
     tar -xzf "$file" -C ~/.blood/bin boot
   )
   ```

## Start a project

`boot new` writes a project, pins its modules in `package.lock` and checks it. `app/main.blood` starts the app, `app/api.blood` lists its resources and migrations, and each resource has a file with its routes, rules, SQL and table, and one with its tests. `app/notes.blood` is an example, written by the command below.

```sh
boot new my-api
cd my-api
blood test
blood build app.main -o server
./server migrate
API_TOKENS=ada=secret ./server
```

Then check it:

```sh
curl http://127.0.0.1:8080/healthz
curl -H 'Authorization: Bearer secret' -H 'Content-Type: application/json' -d '{"text":"milk"}' http://127.0.0.1:8080/notes
```

For several instances, or a database on another machine, add `--postgres`. It is the same API on PostgreSQL, with the connection in `app/database.blood`, and handles `THREADS` requests at once, 10 by default. The pool has one connection more, for `/readyz`. Each route there needs `body_plan: .Worker`, or the server does not start and names the route. Set `DATABASE_URL` in place of `DATABASE_PATH`, and `TEST_DATABASE_URL` for `blood test`. Both need an `sslmode`, see [Deploy](#deploy). Each test replaces a schema named `test_<name>` in that database, so never point it at real data and run only one `blood test` on it at a time. An extension belongs to the whole database and not to one schema, so write `CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public` in a migration, and `public.gin_trgm_ops` where you use it.

In a fresh clone, run `blood check` once even if you only want the tests. Until then, each test after an edit is [several times slower](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/build-latency).

Commit `package.lock`. Settings are environment variables: `HOST`, `PORT`, `DATABASE_PATH`, `API_TOKENS` (`user=token,user=token`), `API_ROLES` (`user=role,user=role`) and `WEB_ORIGINS`.

A web page can call the API only if its origin is in `WEB_ORIGINS`, such as `https://app.example.com,http://localhost:3000`. A request with any other `Origin` answers 403 and does not run, except for `/healthz`. That includes pages served from the address of the API itself, so list that too if you have any. `Cors` does not replace a login: browsers send no `Origin` with links and images, so never change data in a GET. Cookies are not supported, so send the token in the `Authorization` header.

Every answer carries `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` and a `Content-Security-Policy` that allows nothing, except `/healthz`, `/readyz` and what the server itself refuses, such as a 413. A handler that sets one of them itself wins. Do that for an answer that a cache may keep, and for an HTML page, which the policy would leave without styles and scripts. Let the proxy that ends TLS send `Strict-Transport-Security`. In a project from before, add `boot.web.Secured` between `Cors` and `Logged`.

### Settings from files

Not part of the templates. With `boot.settings`, a setting can also stand in `settings.toml`, under the same name as the environment variable, such as `PORT = 8080`. `APP_ENV=production` adds `settings.production.toml`, which wins over the first file. An environment variable wins over both, also an empty one. Keep tokens and passwords in environment variables, because the files belong into Git.

1. In `app/package.blood`, copy the line of `boot.data`, name it `boot.settings` with `path: "packages/settings"` and `caps: [.Env, .Fs, .Stdio]`. Run `blood pkg lock`.
2. In `app/main.blood`, list every name from the calls of `with_env_keys` once. On SQLite that is `const NAMES: [str; 6] = ["DATABASE_PATH", "HOST", "PORT", "API_TOKENS", "API_ROLES", "WEB_ORIGINS"]`. On PostgreSQL, `"DATABASE_URL", "DATABASE_CA_FILE", "THREADS", "STOP_DELAY"` take the place of `"DATABASE_PATH"`, which makes 9. A variable that is not in the list is ignored without a message, so add each new setting here too.
3. Change `env:` to `key:` in front of each field, so that messages have the right name. On PostgreSQL, some of the fields are in `app/database.blood`.
4. Start `main` with `let found = boot.settings.read(NAMES)?`. Replace each `config.Loader.new().with_env_keys([...]).decode<T>()?` with `boot.settings.decode<T>(found)?`.
5. For a list of where each setting comes from, accept `settings` like `pending` and answer it before the database opens:

```blood
if args == ["settings"] {
    std.sys.Stdio.write_out(boot.settings.sources(found, NAMES))?
    return
}
```

`./server settings` then prints lines such as `PORT: settings.toml, line 1` and never a value. The app reads the files in the folder where it starts, so copy them into a container too. A name that the app does not know stops the start, because it is usually a typing mistake. So does a missing `settings.production.toml` when `APP_ENV` asks for it.

## Add a resource

In such a project, let `boot add` write the usual code. Give it a type, a table and the fields, each `text`, `int`, `bool` or the name of a table in `app/`, which makes it a link:

```sh
boot add Task tasks title:text done:bool minutes:int
boot add Step steps task:tasks title:text
blood check && blood lint && blood test
```

It writes `app/tasks.blood` with list, create, read, update and delete for the caller's own rows, a migration, and `app/tasks_tests.blood`. It also connects them in `app/api.blood`, `app/main.blood` and the other tests. A link such as `task:tasks` becomes `task_id`. It must name a row of the same caller, otherwise the answer is 404. The first link also filters the list, as in `/steps?task_id=1`. A row that others link to cannot be deleted and answers 409.

Mark a field to let requests filter or sort the list by it, or both:

```sh
boot add Task tasks title:text:sort done:bool:filter minutes:int:filter:sort
```

`GET /tasks?done=true&sort=-minutes` then lists the longest finished ones first, 100 at a time. Pass the last `id` as `after` with the same filters to get the next ones. Another name in `sort` answers 422, and 404 means that the row `after` is gone, so start again. Each mark except a `bool` filter adds an index, which every write has to update, so mark only what the app needs. Lists on SQLite become [slow](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/queries#lists-that-a-request-can-sort) with many thousand rows per user if they sort and filter at once.

The same place takes the rules of a field:

```sh
boot add Book books title:text:max=80 isbn:text:unique pages:int:min=1:max=9999 shelf:shelves:optional
```

`max` is the most characters of a text or the largest number, `min` the smallest number. Without `max`, a text holds up to 200 characters. A value that breaks a rule answers 422 with the name of its field. `unique` lets a value occur once per user, or once in a table that all users share, and a second one answers 409. Upper and lower case count as different. An `optional` field can be left out or `null`, its type in the code is an `Option`, and a list cannot sort by it. Each `unique` field adds an index, like the marks above.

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

## Add an endpoint by hand

Work in this order in the file of the resource, such as `app/notes.blood`. The compiler names each step you miss.

1. If the table changes, add a migration with the next version number to the list in `app/api.blood`. Never edit one that has been released.
2. Describe the row with `@derive(sql.Row, std.Json)` and the request body with `@derive(std.Json, rules.Rules)`.
3. Declare the operation in the service, such as `Notes`, with its method, path and status. List every failure after `fails`.
4. Implement it in its layer, such as `Notes.Live`. Get the caller with `boot.auth.user(auth)?`, check the input with `boot.data.checked(input)?`, and wrap a query in `boot.data.found(try ...)?` for one row or `boot.data.stored(try ...)?` for the rest. `exec()` returns the number of changed rows: after an `UPDATE` or `DELETE` of one row, `fail std.NotFound {}` when it is 0.

   Write the rules on the fields. `checked` names every wrong field in one answer. New projects have the package for it. An older one needs this line in `app/package.blood`, with the same branch that `boot.data` uses: `Dep { name: "rules", source: .Git { url: "https://github.com/karademirmustafa/blood-rules.git", branch: "main" } }`. Declare `http.Answered` in `fails`:

   ```blood
   @derive(std.Json, rules.Rules)
   struct Task.Input {
       @rules.Rules(min: 1, max: 200)
       title: str,
       @rules.Rules(min: 1)
       minutes: i64,
       @rules.Rules(format: .Email)
       contact: Option<str>,
   }
   ```

   The answer is 422 with `"errors":[{"detail":"must be 1 or more","pointer":"#/minutes"}]`. `min` and `max` count the characters of a text without the spaces around it, so store `input.title.trim()`. They limit a number, and the entries of a list. A text without `min: 1` may be empty, and a field that is `None` passes. [blood-rules](https://github.com/karademirmustafa/blood-rules) has the other rules, such as one of your own or one over several fields. For a rule that needs the database, collect with `boot.data.Problems`: `new`, then `check(field, fine, detail)`, then `done()?`. The compiler refuses code that forgets `done`, and a `?` before it. A missing field or a wrong type is refused before this code runs, one at a time. `boot.data.BadJson`, directly after `Api.Http.App`, gives that answer the same `errors`, such as `#/lines/0/amount`. Add it to a project from before, in `main` and in the tests. For a single value, `boot.data.text(value, max)?` answers a plain 422.
5. Extend `app/notes_tests.blood`: the normal case, no token (401), another user (404) and bad input (422).

[This patch](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/addresses/boot.patch) adds a nested resource with list, create, read and delete.

For an interceptor of your own, headers in an answer, a mapper, rules apart from the SQL, a transaction or an error of your own, follow [Find each layer](https://github.com/karademirmustafa/blood-boot/blob/main/docs/guide/layers.md). Split a resource into such files only when it has rules of its own.

## Allow something only to some users

For a table that all users share, such as categories, `boot add` with `--writers admin` writes all of this, see [above](#add-a-resource). By hand:

1. In the operation, call `boot.auth.user_with_role(auth, "admin")?` instead of `boot.auth.user(auth)?`, and add `boot.auth.Forbidden` to its `fails`. A known user without the role gets 403.
2. Start the app with `API_ROLES=ada=admin,bob=editor`. A user can appear several times. A project from before the templates had `API_ROLES` needs three changes in `main`: the setting `@config.Config(env: "API_ROLES") roles: str = "",` with its name in `with_env_keys`, `boot.auth.Roles(boot.auth.roles(settings.roles)?)` right after `boot.auth.Tokens(...)`, and `boot.auth.InvalidRoles` among the errors.
3. Test both: in the test, put `boot.auth.Roles([("ada", "admin")])` after `boot.auth.Tokens(...)`.

An identity provider can send the roles in its token instead, see below. A change of `API_ROLES` needs a restart.

## Open an operation to everyone

Every operation needs a token unless its declaration says `public: true`:

```blood
    @http.get(path: "/", public: true, body_plan: .Worker)
```

1. Remove `boot.auth.user(auth)?` from the operation in the layer, because it refuses a caller without a token.
2. Change the test: the generated one expects 401 without a token.
3. Do not open an operation whose SQL filters by `owner`, since nobody is the owner then. `boot.auth.Limited` does not count requests without a token, but `boot.auth.LimitedByAddress` does.

This works with `boot.auth.GuardUnlessPublic(Api.Http.contract())` in `main` and in the tests, as in the templates. With `boot.auth.Guard`, every operation stays closed. `boot.describe` shows which ones are public.

## Notice changes of others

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

## Let a caller repeat a request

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

A repeat gets the first answer for a day, and waits if the first request still runs. The same key with other input gets 422. Failures are not kept. What happens outside the database, such as an email, is not covered. Each write with a key takes about 1 ms longer and keeps its answer in the database. That row goes some time after the day, when other keys arrive, so keep answers small, and do not save in them what must be deleted on time. After a release that changes the type of the answer, a repeat from before gets 500. A `std.Redacted` in the input always looks the same, so a changed one is not noticed. Use no key for an operation that sets a password: setting it twice does no harm. Turn the failures into answers as in the section before, with `boot.data.KeyReused` in place of `boot.web.Changed`.

## Call another service

Follow this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/service-call), which a test runs against a slow and a stopped service.

- Use `http.Client` with the layers `boot.web.Traced, http.Client.Retry(...)`, in this order. `Traced` logs each attempt and passes the trace ID on. Do not set `traceparent` yourself, and leave `Traced` out for services you do not run.
- Set `with_timeout` on each request and `deadline_ms` for all attempts. The defaults wait up to 60 seconds for each attempt, and the thread handles nothing else meanwhile. With `boot.web.serve`, that also holds up `/healthz`.
- `Retry` repeats a GET, PUT or DELETE, but not a POST. Keep it so, unless the other service recognizes a repeated request.
- Answer 503 when the other service does not answer, and do not pass its error text on.

## Send traces, logs and metrics

`boot.otel` sends them over OTLP to an [OpenTelemetry](https://opentelemetry.io/) collector or a service that accepts OTLP over HTTP. It is not part of the templates. Follow this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/telemetry):

1. Add `boot.otel` and `boot.metrics` to `app/package.blood` like `boot.data`, with the paths `packages/otel` and `packages/metrics`. `boot.otel` also needs the `caps` `.Env` and `.Stdio`. Add `metrics`, `otel`, `otel.http`, `tls` and `tls.awslc` as in the example, unless they are there. In the SQLite template, also remove the grant for `["http", "tls"]` from `workspace.blood`. Run `blood pkg lock`.
2. In `main`, provide the layers of the example from `std.tasks.PoolTasks` to `http.Client.Reactor`, each only if it is not there yet. Keep `allow_http` and `allow_private_ips` only for a collector in your own network. Add `metrics.Error`, `otel.Error` and `otel.http.Error` to what `main` fails with.
3. Create `meter` and `outbox` as the example does, and call `boot.web.serve`, `serve_threads` or `serve_checked` inside `boot.otel.sending(outbox, meter.registry) { ... }?`.
4. Put `boot.otel.Recorded(outbox)` inside `sending`, before all other layers there, and `boot.metrics.Measured(meter)` after `boot.web.Logged`. In `template-postgres`, both go into `worker`. Only what stands to the right of `Recorded` is sent.
5. Set `OTEL_EXPORTER_OTLP_ENDPOINT`, such as `http://127.0.0.1:4318`, and `OTEL_SERVICE_NAME`. Without the endpoint, the service runs and sends nothing.

Do not put `boot.web.Traced` around `sending`, or each message would record itself. Log messages and their fields are sent too, and with `boot.data.Logged` to the right of `Recorded` also the SQL text of failed statements, without its parameters. So never log personal data or secrets, and never build SQL from values. Allow 10 seconds more for a stop.

## Keep results in memory

`boot.cache` is not part of the templates. Use it for what is read often and changes seldom, after you have measured that the query matters:

1. Add `boot.cache` to `app/package.blood` like `boot.data`, with the path `packages/cache` and `caps: [.Clock, .Scheduler]`, and `Dep { name: "cache", source: .Blood }`. Run `blood pkg lock`.
2. In `main`, before the settings are read, create `let memory = boot.cache.Memory.new(64_000_000, 60)?` once, for at most 64 MB and 60 seconds. Close it with `defer memory.close()` and add `cache.Error` to what `main` fails with. Put `boot.cache.Memory.Live(memory)` before `Notes.Live`. In `template-postgres`, pass `memory` to `worker` like `pool`, so that all threads share it.
3. Add `boot.cache.Store` to the `needs` of the layer and wrap the query:

   ```blood
   boot.data.found(boot.cache.cached("notes/$owner/$id", || try sql"SELECT id, text FROM notes WHERE id = $id AND owner = $owner".query_opt<Note>()))?
   ```

   The key must name everything that the result depends on. Without `$owner`, one user would see the note of another. Build keys from IDs and names of your own, not from free text of a request.
4. After every statement that changes the row, and after its transaction has ended, call `boot.cache.forget("notes/$owner/$id")`. Do it also when the statement failed, because a connection can break after the change was stored: keep the result of `try sql"..."` in a variable, forget, and only then pass it to `boot.data.found` or `stored`.
5. In tests, provide `boot.cache.Off` instead, and test one read after a write with `Memory.Live`.

Failures and missing rows are not kept. The result must be the same after it became JSON and back, which `std.Redacted` is not. The query in `cached` must not call `cached` itself. Each instance has its own memory, so after a write another instance can show the old value until its time is over. Keep that time as short as the data needs, and do not cache what a decision depends on, such as a balance or a permission. With `boot.metrics`, `memory.measured(meter.registry)?` shows `cache_hits_total` and `cache_misses_total`.

### Several instances

When another instance may not show the old value for that long, put Redis 6 or newer behind the memory. In a project from `template-postgres` that has the steps above:

1. Add `boot.redis` to `app/package.blood` like `boot.data`, with the path `providers/redis` and the same `caps`, and `Dep { name: "redis", source: .Blood, caps: [.Clock, .Fs, .Net, .Random] }`. Run `blood pkg lock`.
2. Add `@config.Config(env: "REDIS_URL") redis_url: std.Redacted<str>,` to `Settings` and `"REDIS_URL"` to the keys it is read with.
3. After the settings are read, create `let shared = boot.redis.Redis.open(settings.redis_url.expose(), "notes", 60)?` and close it with `defer shared.close()`. Add `redis.Error` to what `main` fails with. The name keeps apps apart that use the same Redis.
4. Pass `shared: boot.redis.Redis` to `worker` like `memory`, and put `boot.redis.Redis.Near(shared, memory)` in the place of `boot.cache.Memory.Live(memory)`.
5. Put `boot.redis.listening(shared, memory, || { ... })?` around `boot.web.serve_checked(...)?`.

`cached` and `forget` stay as they are. A write shows in the other instances after about 20 ms. While Redis is away, the app goes on with its memory and the database, and sends what was written meanwhile when Redis is back. If an instance stops or crashes before that, the others can show the old value until the seconds of `shared` and `memory` are over, so keep both as short as the data needs. Give Redis an eviction policy such as `allkeys-lru`. Change the name when the fields of a cached type change, because old instances run beside new ones during a release. The [README](https://github.com/karademirmustafa/blood-boot/blob/main/providers/redis/README.md) has the measurements and limits.

## Run work at fixed times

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

## Do work after a request

A mail or a call to another service should not hold up the answer, and must not get lost. Add `boot.jobs` as above, and a migration with `up: boot.jobs.QUEUE`:

- Note the work in the transaction that causes it, in `sql.tx(|mut tx| { ... })`: `boot.jobs.put(tx, "mail", text)?`. `text` is often JSON from `std.json.encode`. A fourth argument is the number of seconds to wait.
- In the process for `jobs`, call `boot.jobs.until_stopped_while(|| boot.jobs.work_next(|tx, work| ...))?`. The inner function looks at `work.kind` and `work.input` and returns a `Result<(), E>`. Everything through `tx` is saved exactly once. Anything else can happen twice, so pass `work.id` on as the key of a repeat.
- For fixed times in the same process, also call `run_due` in the function for `until_stopped_while`.

Failed work is tried 8 times within about 9 hours, then `boot.jobs.given_up()` lists it and `again(id)` starts it over. This [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/scheduled-jobs#work-that-waits-in-a-queue) has all of it.

## Accept tokens of an identity provider

The templates read fixed tokens from `API_TOKENS`. To let users sign in with a service such as Auth0 or Keycloak, follow this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/identity-provider):

1. Add `tls` and the two `awslc` packages of the example to `app/package.blood`, and `std.tasks.PoolTasks` and its layers from `crypto.awslc.Sys` to `http.Client.Reactor` to `main`, each only if it is not there yet. Write `http.Client.Reactor(.{})`, which accepts only HTTPS and public addresses. In the SQLite template, also remove the grant for `["http", "tls"]` from `workspace.blood`. Run `blood pkg lock`.
2. Replace the setting `API_TOKENS` with the three `OIDC_` settings. The audience is the name of your API at the provider.
3. Create `boot.auth.Keys` once, and replace `boot.auth.Tokens(...)` with `boot.auth.Provider(...)`. Its last argument says where the token lists the roles of the user: `["realm_access", "roles"]` for Keycloak, `["roles"]` for Microsoft Entra, and the name of your own claim for Auth0. A wrong place gives nobody a role and is logged. Scopes are not roles: they say what the app asked for, not what its user may do. The guard, `boot.auth.user` and `boot.auth.Roles(...)` stay as they are, so `API_ROLES` can add roles. In `main`, replace `boot.auth.InvalidTokens` with `boot.auth.KeysUnavailable`.

Pages must send the access token for your API, not the ID token. The name of the user is the `sub` of the token, so existing rows of `API_TOKENS` users do not belong to them. Run more than one thread if you can, because one waits while the service asks for keys. Tell the user that Blood calls its `jwt` package unaudited and not for production, and let them decide.

## Sign in users of a web page

A program sends a bearer token, as above. A web page should not keep one, because every script on the page could read it. `boot.login` signs its users in at the provider, or [by a password in the app](#sign-in-users-with-a-password), and gives the browser a cookie that scripts cannot read. Handlers stay as they are. The [example](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/identity-provider/app/browser.blood) has all of it:

1. Add `boot.login` to `app/package.blood` like `boot.auth`, with the path `packages/login`, and the client and `tls` packages of step 1 above. Run `blood pkg lock`.
2. Append a migration with `up: boot.login.TABLE`.
3. Create `boot.login.Login.load(...)` once at the start and close it at the end. `address` is where browsers find the app. At the provider, allow `<address>/login/callback` as the address to return to, and `<address>/` after signing out.
4. Put `boot.login.Users(login)` after the layer that knows the tokens, and `boot.login.Browser(login), boot.login.Callback(login)` right after the guard, inside `Cors`, `Secured` and `Logged`. Both need the database. Put `boot.auth.Roles(...)` after `Users` if `API_ROLES` should count for these users too. `LimitedByAddress` stays between the guard and `Browser`, so that it knows who is signed in. It does not see `/login` and `/login/callback`, where each call can make the app ask the provider, so limit those two in the proxy and run several threads.
5. Let the provider put the roles into the ID token. Keycloak needs "Add to ID token" in the mapper of the roles for that. Otherwise users have no role, and the log says so at each sign-in.

The page sends its user to `/login?to=/tasks`. If an answer is 401, the session is over: go there again. To sign out, submit `<form method="post" action="/logout">`. `boot.login.end_all(name)` signs a user out everywhere, such as after a role was taken away. Until then, the roles are those of the last sign-in, at most `hours` old.

The page and the API must share an origin, so let the web server pass the API's paths on. If it passes on `/api/login` as `/login`, `address` ends with `/api`. With `Cors`, name that origin in `WEB_ORIGINS`. A request with the cookie that changes something must come from a page of that origin, otherwise it gets 403. So does one without a token from a page of another origin, also for an operation that is open to everyone. A `GET` is not checked, so it must not change data. Only one app with `boot.login` can use a host, because the cookies have fixed names. A user of `API_TOKENS` with the same name as a `sub` of the provider is the same user for the app.

### Sign in users with a password

Without a provider, the app keeps the passwords. This [example](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/identity-provider/app/own.blood) has the operation for it:

1. Do steps 1, 2 and 4 above, without the client, `tls` and `Callback`. Create `boot.login.Login.own(address)` once at the start and close it at the end.
2. Store `boot.login.hashed_password(password)?` for a user, never the password. Take passwords as `std.Redacted<str>`, so that no log shows them.
3. Write an operation with `public: true` and `body_plan: .Worker` that checks `boot.login.right_password(password, stored)?`, also with `.None` for a user who does not exist, and fails with `boot.auth.Denied.Unknown` if it is wrong. Otherwise it answers with `login.start(name, roles, cookies)?` as the header `Set-Cookie`.
4. Limit the tries, or somebody can guess passwords without an end. Put `boot.auth.LimitedPath("/session", addresses, proxies)` outside `Browser`, which counts per address and also those who are signed in, and call `tries.count(name)?` first in the operation. Both are `boot.auth.Limits`, such as `new(10, 10)` and `new(60, 60)`: with a stricter limit per address, one caller alone cannot lock out a user. If `proxies` is wrong, all callers share the limit per address. Each check takes about 20 MB of memory and 25 to 30 ms of processor time.

The rest is as above: `Browser` answers `POST /logout`, `end_all(name)` ends all sessions, such as after a new password, and while the database is away a request with a cookie gets 503, not 401, so nobody is sent to sign in again. A user who signs in again keeps the old session unless the operation passes on the header `Cookie`, as in the example. Registering, confirming an address and a forgotten password are yours to write.

## Describe the API as OpenAPI

Other languages can generate a client from an OpenAPI document, and API tools can read it. `boot.describe` is not part of the templates:

1. Add `boot.describe` to `app/package.blood` like `boot.data`, with the path `packages/describe`. Run `blood pkg lock`.
2. Write `@derive(http.Api, boot.describe.Typed)` on `service Api` and on each resource, and add `std.JsonSchema` next to `std.Json` on each type in it. The compiler names the types you miss. A query struct needs `std.Json` and `std.JsonSchema` too.
3. In `main`, put this before the check for unknown commands, and add `boot.describe.Unsupported` to what `main` fails with:

   ```blood
   if args == ["openapi"] {
       let document = match try boot.describe.openapi(Api.Http.contract(), Api.types().mounted("/notes", Notes.types()), "1.0.0") {
           .Ok(json) => json,
           .Err(e) => { std.sys.Stdio.eprintln(e.reason); fail e },
       }
       std.sys.Stdio.write_out(document)?
       return
   }
   ```
4. Do the same for each resource that you add: `.mounted("/tasks", Tasks.types())`. To show the rules on the fields too, name the type: `Tasks.types().ruled<Task.Input>("Task.Input")?`.

`server openapi` then prints the document and needs no settings and no database. Write it again after each change of the API. Read what it [leaves out](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/openapi#limits), such as the body of a 422.

## Avoid these mistakes

- Put the caller in the `WHERE` clause. A row of another user must answer 404, like a row that does not exist.
- Write values into SQL as `$name` or `${expression}` inside `sql"..."`. They become parameters. Never build the text yourself, and never write a value inside quotes: Blood 0.0.30 sends `interval '$days days'` as the text `$1 days`, and PostgreSQL returns wrong rows without an error. Write `$days * interval '1 day'`.
- Keep the layer order `Tokens, Notes.Live, Api.Live, Api.Http.App, BadJson, GuardUnlessPublic, Cors, Secured, Logged, Health`. The guard must wrap the app, `Cors` must wrap the guard because browsers ask for permission without a token, `Secured` must wrap `Cors` so that a refused origin gets the headers too, and `Health` must wrap the guard so that it stays open.
- After a 500 or 503, read the log on standard error. The `span` of a line is the `X-Request-Id` of the answer, so search for that. `boot.data.Logged` names the error and the SQL, without its parameters. On PostgreSQL, `boot.data.Explained` also writes what the database says about SQL that it does not understand, such as `column "txet" does not exist`, and the tests show that line too. A project from before gets it with `layer Said` from `app/database.blood` of the template, and `Said, boot.data.Explained` in place of `boot.data.Logged`. Both layers write what stands in the SQL text itself, so keep secrets out of migrations. `stored` and `found` log a row that does not fit its struct, or is missing where the query needs one, without the SQL. Other errors of your own code are not logged, such as a wrong number of parameters.
- Keep secrets in `std.Redacted<str>`, and never log them or write them into a file in the repository.

## Deploy

The result is one binary. Run `server migrate` once per release, before the new version starts. `server pending` first shows what it would run, with the SQL and a warning for words such as `DROP` or `UPDATE` that can lose data. The warning reads words only, so read the SQL too. The server does not start while the database lacks a migration, and its log names the version. Its user needs to read the table `schema_migrations`. In a project from before, copy both parts of `main` from the template. If `migrate` was interrupted or stopped with an error, fix the cause and run it again: each migration is saved completely or not at all. So it cannot contain statements that PostgreSQL refuses inside a transaction, such as `CREATE INDEX CONCURRENTLY`. If several `migrate` commands start at once, one works and the others wait. A project that still calls `sql.migrate` in `main` should call `boot.data.migrate` instead, after moving to newer modules. Set `HOST=0.0.0.0` only in a container or behind a proxy, because the server has no TLS. SQLite ties the service to one machine.

- Container: adapt this [Dockerfile](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/addresses/Dockerfile).
- Licenses: the binary contains code of others, whose license texts have to go with it. Pass on `LICENSE`, `THIRD-PARTY-NOTICES.md` and `UNICODE-LICENSE.txt`, which are next to the real `blood` program, and the `LICENSE` of Blood Boot. With PostgreSQL, add the texts of AWS-LC from `pkgs/native/*/licenses` in Blood's cache, such as `~/.cache/blood/v1` on Linux.
- Several instances: start from `template-postgres`. It uses `boot.web.serve_checked`, because `serve` handles one request at a time and would wait for the database. Read the [limits](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/postgres#limits) first. End `DATABASE_URL` with `?sslmode=verify-full`, which encrypts the connection and checks the certificate and the host name. The address needs a host name instead of an IP address, and the server TLS 1.3. If the provider signs with an authority of its own, save its certificate as a PEM file and name it in `DATABASE_CA_FILE` (`TEST_DATABASE_CA_FILE` for the tests). Use `?sslmode=disable` only for a database on the same machine. The app does not start without a choice.
- Connection pooler: `open_database` in `template-postgres` notices one such as PgBouncer and then stops preparing statements. Keep that check. Without it, a pooler in transaction mode can silently run the statement of another client and return the wrong rows. In session mode, allow at least `THREADS` + 1 server connections per instance, and count the old and the new ones during a release, or they wait for each other. Only PgBouncer is tested. For another pooler in transaction mode, set `pool.stmt_cache = .Off` yourself. The app connects once at the start, so it stops if it can't reach the database.
- Ready or only alive: with `--postgres`, `/readyz` answers 200 while the instance can work. It answers 503 about 1 second after the database refuses connections, and 3 seconds after it stops answering. Both paths send no query and answer at once, also while every thread waits for the database. Point a load balancer at `/readyz`, and set `STOP_DELAY` to the seconds that the balancer needs to notice. After SIGTERM, `/readyz` answers 503 at once and the instance goes on serving for that long, then stops. A second SIGTERM ends the wait. `/healthz` only says that the process answers, so restart on that one: a restart does not bring a database back. If all instances use one database, its outage makes all of them not ready, and clients then see the error of the load balancer instead of your 503. So the files for Kubernetes below ask `/healthz`.
- Too many requests: with `--postgres`, requests wait for a free thread. Once some have waited without a break for 5 seconds, a thread that gets to a request older than 2 seconds answers 503 with `Retry-After` instead of doing the work. If all threads hang, nobody answers, so give slow operations a time limit. Beyond 1,024 that run or wait, each answers 503 at once. The log then says `requests refused because all threads are busy` once a second, with their number. Add instances or `THREADS`, or make the slow operation faster. A web page on another origin sees these answers only as a failed request.
- Time limit for a request: not part of the templates. With `--postgres`, call `boot.web.serve_thread_within(run, 15_000, [("/reports/{id}", 60_000)])` in `worker` in place of `serve_thread(run)`, and add `std.tasks.Tasks` to what `worker` needs. After that many milliseconds, whatever the request waits for ends as if the connection had broken. A route is named with its whole path, such as `/notes/{id}`. An open transaction is undone, and the operation usually answers 503. Also add `&options=-c%20client_connection_check_interval%3D1000` to the address. Without it, PostgreSQL goes on with the query, which still counts as a connection, and can save a single statement later although its caller got 503. The limit needs twice as many threads. With 10, a process limit of 100 was enough, and with one of 60, some requests had no limit.
- Slow queries: in `template-postgres`, the server ends a statement after 10 seconds, and the request answers 503. `migrate` has no limit. Change it in `open_database`, or set your own in the address with `&options=-c%20statement_timeout%3D5000`. Behind a connection pooler it does not apply, so run `ALTER ROLE app SET statement_timeout = '10s'` there, with a longer one for the role that migrates.
- New version without lost requests: start the new instance, send new requests to it, wait longer than the slowest request takes, then stop the old one with SIGTERM. It finishes what it is working on, with `template-postgres` for at most 15 seconds, but resets connections it has not read yet.
- Kubernetes: copy [app.yaml, migrate.yaml and the Dockerfile](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/kubernetes) for a project made from `template-postgres`. Run the migration Job and wait for it before you apply `app.yaml`. Keep the `preStop` sleep: without it, each release loses requests.
- Changing a table: the old version still runs when `migrate` has finished, so a migration must not break it. Add a required column in [these steps](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/schema-change), and start each `ALTER TABLE` on PostgreSQL with `SET LOCAL lock_timeout = '500ms'; `, or one open transaction can hold up every request. If `migrate` gives up because of that timeout, run it again.
- Limits: a body over 1 MiB answers 413 and headers over 32 KiB, or more than 100 of them, 431. A request that has not arrived completely after 60 seconds is closed, and so is an idle connection. Until then each holds an open file. With a limit of 1024 files, a common default on Linux, about 1,000 slow connections shut everyone else out. Raise it (`ulimit -n`, or `LimitNOFILE` in systemd; the server closes what comes after 10,000 connections), and put a proxy that limits connections per client in front of a public service.
- Limit per user: not part of the templates. In `main`, create `let limits = boot.auth.Limits.new(600, 100)?` once, close it with `defer limits.close()`, and add `boot.auth.InvalidLimit` to what `main` fails with. Order the layers `Api.Http.App, boot.auth.Limited(limits), GuardUnlessPublic`, and put `boot.metrics.Page` between the last two if you use it, so that reading the metrics does not count. In `template-postgres`, pass it to `worker` like `pool`. Each user can then send 100 requests at once and gets 10 back per second. More answer 429 with `Retry-After` in seconds. Each instance counts on its own and starts anew, so with two instances a user can reach twice the limit: divide it by their number. A user whose requests all reach one instance then gets only that share. It protects the service from a user who sends too much. Do not use it for a quota that must be exact. Beyond 100,000 users at the same time, new ones share one limit.
- Limit without a login: `boot.auth.LimitedByAddress(anonymous, proxies)` counts the requests that have no valid token, also those with a guessed one, by the address of the caller. Create `anonymous` like `limits` above, as `Limits` of its own, and put the layer directly after `GuardUnlessPublic`, before `Cors` and `Health`. `proxies` is how many proxies of yours each request passes, such as 1 for one load balancer. Make it a setting, because it differs between your machine and production. With 0, or for a request that passed fewer, no address is known, and all such callers share one limit. So do new addresses beyond 100,000 at the same time. **Only the proxies may be able to reach the app**, because anyone else can write any address into `X-Forwarded-For`. Each proxy must add to that header: `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` in nginx, `option forwardfor` in HAProxy. `boot.auth.address(req, proxies)` gives the address to a layer of your own. It is personal data, so do not log it without a reason.
- Log: two lines per request on standard error, and one more for a token that `boot.auth.Provider` refuses, also for callers without a token. Let the platform rotate them. `log.Stderr(.{ format: .Json })` writes JSON with the trace ID of a caller's `traceparent`. Do not use `X-Request-Id` as a secret.
- Metrics: `boot.metrics` counts and times requests for Prometheus and is not part of the templates.
  1. Add `boot.metrics` to `app/package.blood` like `boot.data`, with the path `packages/metrics`, and `Dep { name: "metrics", source: .Blood }`. Run `blood pkg lock`.
  2. In `main`, create `let meter = boot.metrics.Meter.new()?` once, close it with `defer meter.close()`, and add `metrics.Error` to what `main` fails with. All threads share it. In `template-postgres`, pass it to `worker` like `pool`: one meter per thread would show a different part of the requests each time.
  3. Order the layers `Api.Http.App, boot.metrics.Page(meter), GuardUnlessPublic, Cors, Secured, Logged, boot.metrics.Measured(meter), Health`. Then `/metrics` needs a token, and requests that the guard or `Cors` refuses count too.

  Every valid token can read `/metrics`. Each instance counts only its own requests and starts at zero. The time is that of the handler and the layers inside `Measured`, without waiting for a busy thread, receiving or sending. `/healthz` and requests that the server itself refuses, such as 413 and 431, are missing.

## Finish

Run `blood check`, `blood lint` and `blood test`, then build, start the server and request what you changed. `blood pkg update` moves to the newest modules, or to the release that you name as `tag` in `app/package.blood`: read what changed first.
