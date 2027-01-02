# Modules

Each folder is its own Blood package. They depend only on official ones, and `boot.data` and `boot.describe` also on [blood-rules](https://github.com/karademirmustafa/blood-rules). Use one, or all of them.

| Module | What it gives you |
|---|---|
| [`boot.web`](web/web.blood) | `serve` with a clean stop, `serve_threads` for several requests at once, which answers 503 instead of letting callers wait for long when there are too many, `serve_checked` with `Ready`, which answers 503 at `/readyz` while the database is away or a stop has begun, `Cors`, which lets web pages on listed origins in and refuses requests with any other `Origin`, `Secured`, which adds security headers, `Tagged`, which answers 304 when nothing has changed, `unchanged`, which keeps a caller from overwriting a change that they have not seen, `Logged`, which logs each request, `Traced`, which does the same for calls to other services and passes the ID on, and `Health`, which answers `/healthz`. |
| [`boot.auth`](auth/auth.blood) | `Tokens` names the caller of a bearer token. `Guard` refuses everyone else before the handler runs or the body is parsed. `GuardUnlessPublic` lets everyone use the operations that say `public: true`. The server still receives the body first, up to 1 MB. `Provider` accepts the tokens of an identity provider instead ([example](../experiments/identity-provider/README.md)). `user_with_role` answers 403 to a caller without the role. Roles come from a setting with `Roles`, or from the token of the provider ([example](../experiments/layers/app/api.blood)). `Limited` answers 429 when one user sends too many requests, and `LimitedByAddress` when one address sends too many without a login, also behind proxies. |
| [`boot.describe`](describe/describe.blood) | `json` prints the routes, inputs, types and declared errors of an API, so an agent can learn it without reading the source. `openapi` writes the same as an [OpenAPI](https://spec.openapis.org/oas/v3.1.0.html) 3.1 document with the fields of every type ([example](../experiments/openapi/README.md)). |
| [`boot.metrics`](metrics/metrics.blood) | `Measured` counts and times requests by method, route and status. `Page` shows the numbers at `/metrics` in the format of [Prometheus](https://prometheus.io/docs/instrumenting/exposition_formats/). |
| [`boot.otel`](otel/otel.blood) | `Recorded` and `sending` pass requests, calls, log lines and the numbers of `boot.metrics` to an [OpenTelemetry](https://opentelemetry.io/) collector over OTLP ([example](../experiments/telemetry/README.md)). |
| [`boot.data`](data/data.blood) | `stored` and `found` turn database results into 404, 409, 500 or 503, and log a row that does not fit its type. `Logged` writes failed SQL to the log, without its parameters. `Explained` adds what the database says about it. `migrate` is `sql.migrate` for several processes at once: one works and the others wait. `pending` and `plan` show what it would do, and `migrated` refuses to go on without it. `text` trims and limits input. `checked` reads the rules on the fields of a type, written with [blood-rules](https://github.com/karademirmustafa/blood-rules), and answers 422 with every wrong field, as in [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html#section-3). `Problems` does the same for rules that a field cannot carry, and the layer `BadJson` for a field that is missing or has the wrong type. `Once` does the work of a repeated request only once and gives the first answer again. |
| [`boot.query`](query/query.blood) | Conditions for SQL whose value must have the type of the column: `eq`, `gt`, `one_of`, `same` for joins, `set` and others. `page` lets a request choose the order of a list and continue after a row. `has_columns` checks in a test that the database has the columns of a struct ([example](../experiments/queries/README.md)). |
| [`boot.cache`](cache/cache.blood) | `cached` keeps the result of a query for a while and runs it once for all threads that ask, `forget` drops it after a write. `Memory` has a limit in bytes and in seconds, and counts hits and misses for `boot.metrics` ([example](../docs/guide/layers.md#caching)). With several instances, add [`boot.redis`](../providers/redis/README.md). |
| [`boot.settings`](settings/settings.blood) | `read` merges `settings.toml`, a file per environment, `.env` and environment variables, and refuses names that the app does not know. `API_TOKENS_FILE` reads a secret from a file that Docker or Kubernetes mounts. `decode` puts them into a struct and says which one is missing. `sources` lists where each one comes from, without its value. |
| [`boot.jobs`](jobs/jobs.blood) | `run_due` runs scheduled work in one of several instances and starts over when that one dies. Needs PostgreSQL ([example](../experiments/scheduled-jobs/README.md)). |

Layers wrap from left to right, so the health check stays open, browsers can ask for permission, and everything else needs a token:

```blood
provide { boot.auth.Tokens(tokens), Api.Live, Api.Http.App, boot.auth.Guard, boot.web.Cors(boot.web.origins("https://app.example.com")?), boot.web.Secured, boot.web.Logged, boot.web.Health } {
    boot.web.serve("127.0.0.1", 8080)?
}
```

`serve` handles one request at a time. With a database that waits on the network, use `serve_threads`, as the [PostgreSQL example](../experiments/postgres/app/main.blood) does. There, one more thread holds all connections, so slow requests delay the others only when each thread has one. Each route needs `body_plan: .Worker`, or the start fails and names the route.

`boot.describe.json` lists the errors that an operation declares. Invalid input, `http.Answered` (used by `checked` and `Problems`) and layers such as a login can add others. Names have no namespace. A query struct appears as one optional input with the parameter's name, but a request sends the struct's fields.

The compiler knows where the code is, so the JSON does not repeat it. `blood map app --outline --json` lists the file of every definition in the package `app`, and `blood show app.Api --json` prints the source of one. Neither gives line numbers. Types from other packages, such as `boot.data.Database`, are listed under their own package.

The [address app](../experiments/addresses/boot/app/main.blood) uses `boot.web`, `boot.auth` and `boot.data`. Names can change until 0.1.0.
