# Changelog

## 0.1.0

The first version with a promise: names stay the same within 0.1.x, and 0.2 may change them with written steps. [What a version promises](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/docs/VERSIONS.md) has the details. Blood itself is still pre-alpha, and [what a company would miss](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/research/COMPANIES.md) is a page of its own.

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
  from=https://github.com/karademirmustafa/blood-boot/releases/download/v0.1.0
  cd "$(mktemp -d)"
  curl -fsSLO "$from/$file" -O "$from/SHA256SUMS"
  grep "$file" SHA256SUMS | shasum -a 256 -c
  tar -xzf "$file" -C ~/.blood/bin boot
)
```

The `export` lasts until you close the terminal, so add that line to your shell profile. Blood, its cache and a first project take about 900 MB.

Then start a project with `boot new my-api`, which takes about half a minute the first time, and follow [Build your first API](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/docs/guide/first-api.md).

If you want to check that GitHub built the archive from this repository, download it once more with the [GitHub CLI](https://cli.github.com):

```sh
gh release download v0.1.0 -R karademirmustafa/blood-boot -p "boot-$(uname -s)-$(uname -m).tar.gz"
gh attestation verify "boot-$(uname -s)-$(uname -m).tar.gz" -R karademirmustafa/blood-boot
```

### New

- **Rules on fields.** `@rules.Rules(min: 1, max: 200)` checks the input, names every wrong field in one answer and shows in the OpenAPI document. `boot add` writes them.
- **Sign-in for web pages.** `boot.login` uses an identity provider or passwords of your own, and keeps the sessions in the database. [How to add it](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/skills/blood-boot/references/sign-in.md)
- **Work after the answer.** `boot.jobs.put` notes it in the transaction that causes it, and any instance does it later, also after a crash. Needs PostgreSQL.
- **Safe repeats.** With an `Idempotency-Key`, `boot.data.Once` does the work once and gives the first answer again.
- **Cache.** `boot.cache` keeps results in memory, and `boot.redis` shares them between instances.
- **Load**, with PostgreSQL. One slow query no longer holds up other requests. Requests that wait too long for a thread answer 503, and `serve_thread_within` ends requests that take too long.
- **Settings.** New projects read `.env`, `settings.toml`, a file per environment, and secrets from mounted files, such as `API_TOKENS_FILE=/run/secrets/tokens`. If a setting is missing or has the wrong type, the server names it without its value. A project from before needs [these steps](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/skills/blood-boot/references/settings-files.md#a-project-from-before).
- **Updates that do not overwrite each other**, and answers of 304, with an `ETag`.
- **Limits by address** for callers without a token, also behind proxies.
- **`boot dev`** builds, migrates and restarts the app after each save. `boot extend` adds fields to a resource that exists, and `boot bom` lists the packages of a project as CycloneDX.
- **New projects** come with a Dockerfile, a GitHub check and an `AGENTS.md` for coding agents.
- **Errors say more.** The log has PostgreSQL's reason for refusing a statement, and an answer names the field of JSON that does not fit.

Only some of this is part of a new project. The [skill](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/skills/blood-boot/SKILL.md) says how to add the rest.

### Measured

On PostgreSQL with sign-in, limits, metrics, `ETag` and a time limit on, an API uses 7 to 9 MB of memory, and its binary has 6.6 MB. Sending telemetry brings the memory to 26 MB. [The comparison with Spring Boot](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/experiments/spring-boot/README.md) has speed, start and build times, how we measured them, and what they do not show.

### Move a project from 0.1.0-alpha.1

Commit your project first. Then:

1. Install the new `boot` as above. The old one writes resources that step 3 would have to change again.
2. In `app/package.blood`, set `tag` to `v0.1.0` for every `boot` module and run `blood pkg update`.
3. Only with PostgreSQL: add `body_plan: .Worker` to every route, such as `@http.get(path: "/{id}", body_plan: .Worker)`. This does it for routes that stand on one line:

   ```sh
   perl -pi -e 's/\)$/, body_plan: .Worker)/ if /\@http\.(get|head|post|put|patch|delete)\(/ && !/body_plan/' app/*.blood
   ```

   Without it, `blood check` and `blood test` pass, but the server ends at the start and its log names the route.
4. Run `blood check` and `blood test`, then build and start the server.

What behaves differently afterwards:

- A path that does not exist answers 404, and a wrong method 405, also without a token. Before, both answered 401.
- With PostgreSQL, when requests have waited for a thread without a break for 5 seconds, those older than 2 seconds answer 503 with `Retry-After`. Before, all of them waited.
- `boot add` and `boot extend` ask you to add the package `rules` once, and print the line for it. A project that followed the main branch has that line already: change `branch: "main"` in it to `tag: "v0.1.0"`.
- A project keeps its own `main` and `database.blood`. So the limit of 10 seconds per SQL statement and the messages of PostgreSQL in the log come only with new projects. To have them, copy those parts from the [template](https://github.com/karademirmustafa/blood-boot/tree/v0.1.0/skills/blood-boot/template-postgres/app).

### Good to know

- Projects need Blood 0.0.30. A later move to Blood 2027.1.1 changes `main` and every layer of your own, so we do not plan it before 0.2.
- Blood's TLS, JWT and cryptography packages say themselves that nobody has audited them. Put a proxy in front of a public service.
- A bug such as an index out of range ends the whole process, not only its request. Run the server under something that restarts it, such as Docker, systemd or Kubernetes.
- With PostgreSQL, reads are 10 to 15 percent slower than before the change that keeps slow queries from holding up others.
- Missing, among others: file uploads, compressed answers, a circuit breaker for other services, log levels at runtime, and databases other than SQLite and PostgreSQL. [The list](https://github.com/karademirmustafa/blood-boot/blob/v0.1.0/research/SPRING-BOOT.md) has the order.
- `boot add`, `boot extend` and `boot remove` expect the files as the template writes them.
- Tested on Linux x86-64, Linux arm64 and macOS on Apple silicon. Needs macOS 15, or a Linux with glibc 2.36 such as Debian 12, or newer. Windows is not tested. Blood also asks for a [CPU from recent years](https://github.com/anomalyco/blood#get-started).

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
