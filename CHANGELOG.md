# Changelog

## Unreleased

- `boot bom` lists the packages of a project as CycloneDX.
- New projects read settings from `.env` and secrets from mounted files, such as `API_TOKENS_FILE=/run/secrets/tokens`. If one is missing or has the wrong type, the server names it without its value. A project from before needs [these steps](https://github.com/karademirmustafa/blood-boot/blob/main/skills/blood-boot/references/settings-files.md#a-project-from-before).

### Move a project from 0.1.0-alpha.1

Commit your project first. Then:

1. Install the new `boot`. The old one writes resources that step 3 would have to change again.
2. In `app/package.blood`, set `tag` to the new version for every `boot` module and run `blood pkg update`.
3. Only with PostgreSQL: add `body_plan: .Worker` to every route, such as `@http.get(path: "/{id}", body_plan: .Worker)`. This does it for routes that stand on one line:

   ```sh
   perl -pi -e 's/\)$/, body_plan: .Worker)/ if /\@http\.(get|head|post|put|patch|delete)\(/ && !/body_plan/' app/*.blood
   ```

   Without it, `blood check` and `blood test` pass, but the server ends at the start and its log names the route.
4. Run `blood check` and `blood test`, then build and start the server.

What behaves differently afterwards:

- A path that does not exist answers 404, and a wrong method 405, also without a token. Before, both answered 401.
- With PostgreSQL, when requests have waited for a thread without a break for 5 seconds, those older than 2 seconds answer 503 with `Retry-After`. Before, all of them waited.
- `boot add` and `boot extend` ask you to add the package `rules` once, and print the line for it.
- A project keeps its own `main` and `database.blood`. So the limit of 10 seconds per SQL statement and the messages of PostgreSQL in the log come only with new projects. To have them, copy those parts from the [template](https://github.com/karademirmustafa/blood-boot/tree/main/skills/blood-boot/template-postgres/app).

## 0.1.0-alpha.1

The first version to build your own projects on. It is a preview: names and the layer order in `main` may still change before 0.1.0.

### Install

You need Git, curl, and Clang 16 or newer (18 or newer on Linux arm64, Apple Clang 17 or newer on a Mac).

```sh
curl -fsSL https://blood-lang.org/install.sh | sh
export PATH="$HOME/.blood/bin:$PATH"
blood toolchain install 0.0.30
```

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

The `export` lasts until you close the terminal, so add that line to your shell profile. Blood, its cache and a first project take about 900 MB.

Then start a project with `boot new my-api`, which takes about half a minute the first time, and follow [Build your first API](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0-alpha.1/docs/guide/first-api.md).

### What works

- `boot new` starts an API on SQLite or PostgreSQL. `boot add` and `boot remove` write or remove a table with its routes, rules, migration and tests. Fields can be optional, unique, limited in length or range, filtered and sorted.
- Sign-in with fixed tokens or an identity provider, roles, public operations, CORS, security headers and a request limit per user.
- Input checks, error answers in one format, transactions, migrations for several instances at once, `server pending` to see their SQL first, and SQL conditions that the compiler checks.
- Request logs, `/healthz`, `/readyz` with PostgreSQL, metrics, and traces, logs and metrics over OTLP.
- Scheduled jobs in one of several instances, an OpenAPI document, and examples for containers and Kubernetes.

The limit per user, identity providers, metrics, OTLP, jobs and OpenAPI are not part of a new project. The [skill](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0-alpha.1/skills/blood-boot/SKILL.md) shows how to add each one. Jobs need PostgreSQL.

Tested on Linux x86-64, Linux arm64 and macOS on Apple silicon. Needs macOS 15, or a Linux with glibc 2.36 such as Debian 12, or newer. Blood also asks for a [CPU from recent years](https://github.com/anomalyco/blood#get-started).

### Missing until 0.1.0

- Rules declared on fields and shown in OpenAPI, and adding a field to an existing resource
- A cache, a time limit per request, 503 when overloaded, and the caller's address behind a proxy
- Settings from files, and sign-in for browsers
- Measurements of the complete core

### Good to know

- Projects need Blood 0.0.30. A later move to Blood 2027.1.1 changes `main` and every layer of your own.
- Blood's TLS and JWT packages say themselves that nobody has audited them. Put a proxy in front of a public service.
- Run the server under something that restarts it, such as systemd, Docker or Kubernetes. A bug such as an index out of range ends the whole process, not only its request.
- On PostgreSQL, one query that waits for a lock also holds up other requests on its thread. Add `&options=-c%20statement_timeout%3D5000` to the `DATABASE_URL` of the server to end such a query after 5 seconds. Leave it out for `server migrate` and for jobs, which may need longer. We have not tried it through PgBouncer.
- `boot new` writes no Dockerfile and no CI workflow yet. The [skill](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0-alpha.1/skills/blood-boot/SKILL.md#deploy) links to examples.
- `boot add` and `boot remove` expect the files as the template writes them. Windows is not tested.
- To move to a newer release, change `tag` in `app/package.blood` and run `blood pkg update`.
