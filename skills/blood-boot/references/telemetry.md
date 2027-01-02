# Send traces, logs and metrics

`boot.otel` sends them over OTLP to an [OpenTelemetry](https://opentelemetry.io/) collector or a service that accepts OTLP over HTTP. It is not part of the templates. Follow this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/telemetry):

1. Add `boot.otel` and `boot.metrics` to `app/package.blood` like `boot.data`, with the paths `packages/otel` and `packages/metrics`. `boot.otel` also needs the `caps` `.Env` and `.Stdio`. Add `metrics`, `otel`, `otel.http`, `tls` and `tls.awslc` as in the example, unless they are there. In the SQLite template, also remove the grant for `["http", "tls"]` from `workspace.blood`. Run `blood pkg lock`.
2. In `main`, provide the layers of the example from `std.tasks.PoolTasks` to `http.Client.Reactor`, each only if it is not there yet. Keep `allow_http` and `allow_private_ips` only for a collector in your own network. Add `metrics.Error`, `otel.Error` and `otel.http.Error` to what `main` fails with.
3. Create `meter` and `outbox` as the example does, and call `boot.web.serve`, `serve_threads` or `serve_checked` inside `boot.otel.sending(outbox, meter.registry) { ... }?`.
4. Put `boot.otel.Recorded(outbox)` inside `sending`, before all other layers there, and `boot.metrics.Measured(meter)` after `boot.web.Logged`. In `template-postgres`, both go into `worker`. Only what stands to the right of `Recorded` is sent.
5. Set `OTEL_EXPORTER_OTLP_ENDPOINT`, such as `http://127.0.0.1:4318`, and `OTEL_SERVICE_NAME`. Without the endpoint, the service runs and sends nothing.

Do not put `boot.web.Traced` around `sending`, or each message would record itself. Log messages and their fields are sent too, and with `boot.data.Logged` to the right of `Recorded` also the SQL text of failed statements, without its parameters. So never log personal data or secrets, and never build SQL from values. Allow 10 seconds more for a stop.
