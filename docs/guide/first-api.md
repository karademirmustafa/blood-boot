# Build your first API

You will start a small API with token login, a database and a health check. Then you add a resource with one command, change a rule by hand and test it.

You need Git, curl, and Clang 16 or newer (18 or newer on Linux arm64, Apple Clang 17 or newer on a Mac). CI has these tools already and runs every later step on Linux x86-64 and arm64 and on Macs with Apple silicon.

## 1. Install the tools

Install [Blood](https://github.com/anomalyco/blood#get-started) and the version that Blood Boot needs:

```sh
curl -fsSL https://blood-lang.org/install.sh | sh
export PATH="$HOME/.blood/bin:$PATH"
blood toolchain install 0.0.30
```

The `export` lasts until you close the terminal. Then download `boot`, the command line tool of Blood Boot. It is one file, and projects that it starts use the modules of the same version:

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

## 2. Start a service

A new project has one resource, for notes:

```sh
boot new my-api
cd my-api
blood test
blood build app.main -o server
./server migrate
```

Each part has a file of its own in `app/`:

| File | Contents |
|---|---|
| `main.blood` | Settings from environment variables, and how the app starts |
| `api.blood` | The list of resources, and the history of the tables |
| `notes.blood` | One resource: its JSON, its routes, its rules with the SQL, and its table |
| `notes_tests.blood` | Requests that prove the above |
| `package.blood` | The modules that the app uses |

`boot new` also downloads the modules and pins their exact versions in `package.lock`. `./server migrate` creates the database file `app.db`. Start the server with one user, `ada`, and a token of your choice:

```sh
API_TOKENS=ada=secret ./server
```

It prints nothing when it is ready. In a second terminal:

```console
$ curl -H 'Authorization: Bearer secret' -H 'Content-Type: application/json' -d '{"text":"milk"}' http://127.0.0.1:8080/notes
{"id":1,"text":"milk"}
$ curl http://127.0.0.1:8080/notes/1
{"title":"Unauthorized","status":401,"detail":"authentication required"}
$ curl http://127.0.0.1:8080/healthz
ok
```

The first terminal now shows when each request began and ended, with its route, status and duration, except those to `/healthz`. The `span` is the same as `X-Request-Id` in the answer.

Press Ctrl-C to stop the server.

While you work on the app, `boot dev` does these steps for you: it builds, migrates and starts the app, and does so again after each save. If that fails, the last version goes on answering, or is started again. Requests need the token `dev`, unless you set `API_TOKENS`.

From version 0.1.0 on, a file `.env` in the project can hold the line `API_TOKENS=ada=secret`, and `./server` is enough. Git ignores that file.

## 3. Add a resource

Give a type, a table and its fields:

```console
$ boot add Task tasks title:text minutes:int
wrote app/tasks.blood
wrote app/tasks_tests.blood
wrote app/api.blood
wrote app/main.blood
wrote app/notes_tests.blood
```

`app/tasks.blood` has the same layout as `app/notes.blood`. It lists, creates, reads, updates and deletes tasks. Each user sees only their own. The [skill](../../skills/blood-boot/SKILL.md#add-a-resource) explains links between resources, lists that a request can filter and sort, and what the command refuses. `boot remove notes` takes the notes out again. This page still needs them.

## 4. Change a rule

The result is ordinary code. Say a task must take between 1 minute and a day. Write the test first, in `app/tasks_tests.blood` below the line that sends `"{}"`:

```blood
            assert http.call(.Post, "/tasks", ada, r#"{"title":"x","minutes":0}"#).status == 422
            assert http.call(.Put, "/tasks/1", ada, r#"{"title":"x","minutes":0}"#).status == 422
```

`blood test` now fails, because the API still accepts 0. Write the rule on the field, in `Task.Input` in `app/tasks.blood`:

```blood
    @rules.Rules(min: 1, max: 1440)
```

It goes above `minutes: i64,`. `create` and `update` both check the whole type with `boot.data.checked(input)?`, so there is nothing else to change.

Check it:

```console
$ blood check
ok: check
$ blood test
ok listed=0 picked=2 executed=2 passed=2 failed=0 skipped=0 refused=0
```

The tests send requests straight to your routes and use a database in memory, so they need no port and leave no files.

## 5. Try it

```sh
blood build app.main -o server
./server migrate
API_TOKENS=ada=secret ./server
```

```console
$ curl -H 'Authorization: Bearer secret' -H 'Content-Type: application/json' -d '{"title":"Water the plants","minutes":10}' http://127.0.0.1:8080/tasks
{"id":1,"title":"Water the plants","minutes":10}
$ curl -H 'Authorization: Bearer secret' http://127.0.0.1:8080/tasks
[{"id":1,"title":"Water the plants","minutes":10}]
$ curl -H 'Authorization: Bearer secret' -H 'Content-Type: application/json' -d '{"title":"","minutes":0}' http://127.0.0.1:8080/tasks
{"title":"Unprocessable Content","status":422,"errors":[{"detail":"must not be empty","pointer":"#/title"},{"detail":"must be 1 or more","pointer":"#/minutes"}]}
```

A form can show every error next to its field, because the answer lists them all.

`server` is one file that you can copy to another machine with the same system. The skill describes [containers, PostgreSQL and several instances](../../skills/blood-boot/references/deploy.md).

## Work in short loops

| When you want to | Run | Why |
|---|---|---|
| Know whether an edit is valid | `blood check` | Takes about a second. Run it once before the first test, which makes later tests [several times faster](../../experiments/build-latency/README.md). |
| Run one test | `blood test -k "work with tasks"` | Runs only the tests whose name matches |
| See what a file contains | `blood map app/tasks.blood --sig` | Prints signatures instead of the whole file |
| Find who uses something before changing it | `blood show --callers --all app.Tasks.migration` | Lists direct and indirect users. Without `--all` it [can miss some](../../experiments/change-impact/README.md). |
| Look up a library function | `blood show --sig --docs boot.data.found` | Shows the version your project uses |
| Learn a topic | `blood guide http` | Matches the pinned compiler. Online documentation may be newer. |

An error names the exact place and often the fix. With `input.titel` instead of `input.title`:

```console
$ blood check
[check] rejected unknown_field: no `titel` field on app.Task.Input: did you mean `title`? it has `title`, `minutes` (app.Tasks.Live) at app/tasks.blood:51:21 (expr 10)
  --> app/tasks.blood:51:21
   |
51 |         let title = input.titel.trim()
error: 1 definition(s) refused
```

## Work with a coding agent

Install the [skill](../../README.md#use-it-with-a-coding-agent), which teaches an agent these steps. Some habits help with any agent:

- Name one endpoint and its expected answers per request.
- Have it write the failing test first, then run `blood check` and `blood test` after each edit.
- Ask it to look things up with `blood map`, `blood show` and `blood guide`. Blood is new and changes often, so a model may write syntax from another version.

We have not measured how much this saves. The [agent comparison](https://github.com/karademirmustafa/blood-boot/issues/52) will.
