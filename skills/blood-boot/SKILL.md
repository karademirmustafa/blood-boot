---
name: blood-boot
description: Build, change, test or deploy an HTTP API in the Blood language with the Blood Boot modules (`boot.web`, `boot.auth`, `boot.data`). Use when a project depends on one of them, or when the user wants a backend, REST API or JSON service in Blood with token login, SQLite or PostgreSQL, health checks or migrations. Not for web pages.
---

# Blood Boot

Blood Boot is a set of small, independent modules on top of Blood's own `http` and `sql` packages. It is a preview: names can change, and only Blood 0.0.30 is supported.

## Find it here

A project from `boot new` has an `AGENTS.md` with its files, commands and the usual changes. Read that first. It is enough for most changes. An older project has none: read the one for [SQLite](template/AGENTS.md) or [PostgreSQL](template-postgres/AGENTS.md) instead. This page says how to start a project and add to it. Open one of these only when the task needs it:

| Task | Read |
|---|---|
| Marks for fields, links, shared tables, and how to extend or remove a resource | [resources.md](references/resources.md) |
| Allow something only to some users, or to everyone without a login | [access.md](references/access.md) |
| Put it into production: container, PostgreSQL, several instances, overload, time limits, limits, log, metrics (`boot.metrics`) | [deploy.md](references/deploy.md) |
| Let web pages on other origins call it, or change security headers and caching | [web-pages.md](references/web-pages.md) |
| Accept tokens of Auth0, Keycloak or another identity provider (`boot.auth.Provider`) | [identity-provider.md](references/identity-provider.md) |
| Sign in the users of a web page, at a provider or with a password (`boot.login`) | [sign-in.md](references/sign-in.md) |
| Keep two people from overwriting each other, or answer 304 (`boot.web.Tagged`) | [etag.md](references/etag.md) |
| Let a caller repeat a request safely (`Idempotency-Key`, `boot.data.Once`) | [repeats.md](references/repeats.md) |
| Call another service (`boot.web.Traced`) | [services.md](references/services.md) |
| Keep results in memory or Redis (`boot.cache`, `boot.redis`) | [cache.md](references/cache.md) |
| Run work at fixed times, or after the answer so that it survives a restart (`boot.jobs`) | [jobs.md](references/jobs.md) |
| Send traces, logs and metrics to OpenTelemetry (`boot.otel`) | [telemetry.md](references/telemetry.md) |
| Describe the API as OpenAPI (`boot.describe`) | [openapi.md](references/openapi.md) |
| Add a setting, or read settings and secrets from files (`boot.settings`) | [settings-files.md](references/settings-files.md) |
| Bring a project from an older `boot new` up to date | [older-projects.md](references/older-projects.md) |
| Filters that vary (`boot.query`) | [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/queries) |
| An interceptor, a mapper, a transaction, an error or headers of your own | [layers.md](https://github.com/karademirmustafa/blood-boot/blob/main/docs/guide/layers.md) |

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

`boot new` writes a project, pins its modules in `package.lock` and checks it. `app/notes.blood` is an example of a resource.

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

While you work on the app, run `boot dev` instead. After each save it builds, migrates and restarts the app, and says how long that took. If the new version does not build or migrate, the last one goes on answering. If it does not start within ten seconds, the last one is started again, but a migration that has run stays in the database. Without `API_TOKENS`, the token is `dev`, only this computer can reach the app, and a role needs `API_ROLES=dev=admin`. All other settings are the same, such as `PORT=8081 WEB_ORIGINS=http://localhost:8080 boot dev` beside a web page on port 8080. It runs new migrations at once, so use it only with a database for development. It does not run the tests.

For several instances, or a database on another machine, add `--postgres`. It is the same API on PostgreSQL, with the connection in `app/database.blood`, and handles `THREADS` requests at once, 10 by default. The pool has one connection more, for `/readyz`. Each route there needs `body_plan: .Worker`, or the server does not start and names the route. Set `DATABASE_URL` in place of `DATABASE_PATH`, and `TEST_DATABASE_URL` for `blood test`. Both need an `sslmode`, see [Deploy](references/deploy.md). Each test replaces a schema named `test_<name>` in that database, so never point it at real data and run only one `blood test` on it at a time. An extension belongs to the whole database and not to one schema, so write `CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public` in a migration, and `public.gin_trgm_ops` where you use it.

In a fresh clone, run `blood check` once even if you only want the tests. Until then, each test after an edit is [several times slower](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/build-latency).

Commit `package.lock`, and never `.env`. Settings are environment variables, or from 0.1.0 on lines in `.env` on your own machine: `HOST`, `PORT`, `DATABASE_PATH`, `API_TOKENS` (`user=token,user=token`), `API_ROLES` (`user=role,user=role`) and `WEB_ORIGINS`. Projects from version 0.1.0 on can also do this: in production, let `API_TOKENS_FILE` name a file with the value, see [Settings](references/settings-files.md). If one is missing or has the wrong type, the server does not start and names it, without its value.

## Add a resource

In such a project, let `boot add` write the usual code. Give it a type, a table and the fields, each `text`, `int`, `bool` or the name of a table in `app/`, which makes it a link:

```sh
boot add Task tasks title:text done:bool minutes:int
boot add Step steps task:tasks title:text
blood check && blood lint && blood test
```

It writes `app/tasks.blood` with list, create, read, update and delete for the caller's own rows, a migration, and `app/tasks_tests.blood`. It also connects them in `app/api.blood`, `app/main.blood` and the other tests. A link such as `task:tasks` becomes `task_id`. It must name a row of the same caller, otherwise the answer is 404. The first link also filters the list, as in `/steps?task_id=1`. A row that others link to cannot be deleted and answers 409.

Marks after a field change its rules and the list:

```sh
boot add Book books title:text:max=80:sort isbn:text:unique pages:int:min=1:max=9999 shelf:shelves:optional
boot add Category categories name:text:sort --writers admin
boot extend tasks due:int:optional status:text:default=open:max=20
boot remove notes
```

The second line makes a table that all users read and only the role `admin` changes. `boot extend` adds fields that clients may set to a resource that exists. `boot remove` takes the sample out. Commit before the last two. The commands refuse what they cannot do, say why, and then change nothing. [resources.md](references/resources.md) has each mark and its limits.

The result is ordinary code that the generated tests cover. Change the rules to what the user asked for.

## Add an endpoint by hand

Work in this order in the file of the resource, such as `app/notes.blood`. The compiler names each step you miss.

1. If the table changes, add a migration with the next version number to the list in `app/api.blood`. Never edit one that has been released.
2. Describe the row with `@derive(sql.Row, std.Json)` and the request body with `@derive(std.Json, rules.Rules)`.
3. Declare the operation in the service, such as `Notes`, with its method, path and status. List every failure after `fails`.
4. Implement it in its layer, such as `Notes.Live`. Get the caller with `boot.auth.user(auth)?`, check the input with `boot.data.checked(input)?`, and wrap a query in `boot.data.found(try ...)?` for one row or `boot.data.stored(try ...)?` for the rest. `exec()` returns the number of changed rows: after an `UPDATE` or `DELETE` of one row, `fail std.NotFound {}` when it is 0.

   Write the rules on the fields. `checked` names every wrong field in one answer. Declare `http.Answered` in `fails`:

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

   The answer is 422 with `"errors":[{"detail":"must be 1 or more","pointer":"#/minutes"}]`. `min` and `max` count the characters of a text without the spaces around it, so store `input.title.trim()`. They limit a number, and the entries of a list. A text without `min: 1` may be empty, and a field that is `None` passes. [blood-rules](https://github.com/karademirmustafa/blood-rules) has the other rules, such as one of your own or one over several fields. For a rule that needs the database, collect with `boot.data.Problems`: `new`, then `check(field, fine, detail)`, then `done()?`. The compiler refuses code that forgets `done`, and a `?` before it. A missing field or a wrong type is refused before this code runs, one at a time, and `boot.data.BadJson` gives it the same `errors`. For a single value, `boot.data.text(value, max)?` answers a plain 422.
5. Extend `app/notes_tests.blood`: the normal case, no token (401), another user (404) and bad input (422).

[This patch](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/addresses/boot.patch) adds a nested resource with list, create, read and delete.

For an interceptor of your own, headers in an answer, a mapper, rules apart from the SQL, a transaction or an error of your own, follow [Find each layer](https://github.com/karademirmustafa/blood-boot/blob/main/docs/guide/layers.md). Split a resource into such files only when it has rules of its own.

## Avoid these mistakes

- Put the caller in the `WHERE` clause. A row of another user must answer 404, like a row that does not exist.
- Write values into SQL as `$name` or `${expression}` inside `sql"..."`. They become parameters. Never build the text yourself, and never write a value inside quotes: Blood 0.0.30 sends `interval '$days days'` as the text `$1 days`, and PostgreSQL returns wrong rows without an error. Write `$days * interval '1 day'`.
- Keep the layer order `Tokens, Notes.Live, Api.Live, Api.Http.App, BadJson, GuardUnlessPublic, Cors, Secured, Logged, Health`. The guard must wrap the app, `Cors` must wrap the guard because browsers ask for permission without a token, `Secured` must wrap `Cors` so that a refused origin gets the headers too, and `Health` must wrap the guard so that it stays open.
- After a 500 or 503, read the log on standard error. The `span` of a line is the `X-Request-Id` of the answer, so search for that. `boot.data.Logged` names the error and the SQL, without its parameters. On PostgreSQL, `boot.data.Explained` also writes what the database says about SQL that it does not understand, such as `column "txet" does not exist`, and the tests show that line too. Both layers write what stands in the SQL text itself, so keep secrets out of migrations. `stored` and `found` log a row that does not fit its struct, or is missing where the query needs one, without the SQL. Other errors of your own code are not logged, such as a wrong number of parameters.
- Keep secrets in `std.Redacted<str>`, and never log them or write them into a file that Git tracks. Only `.env` and files outside the repository may hold them.

## Finish

Run `blood check`, `blood lint` and `blood test`, then build, start the server and request what you changed. `blood pkg update` moves to the newest modules, or to the release that you name as `tag` in `app/package.blood`. Follow the steps for it in the [changelog](https://github.com/karademirmustafa/blood-boot/blob/main/CHANGELOG.md) first, and start the server afterwards: some changes show neither in `check` nor in `test`.
