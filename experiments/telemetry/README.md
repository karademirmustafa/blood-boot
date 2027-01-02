# Traces, logs and metrics in one place

Two instances of a small service call each other and send what happened to an [OpenTelemetry](https://opentelemetry.io/) collector over OTLP. From there it can go to any backend that the collector supports. [main.blood](app/main.blood) has all of it: `boot.otel`, `boot.metrics`, and `Logged` and `Traced` of `boot.web`.

## Check it

Take the collector out of its official image, then run the script from the repository root with the [pinned toolchain](../toolchain/README.md):

```sh
docker create --name otelcol otel/opentelemetry-collector:0.167.0
docker cp otelcol:/otelcol . && docker rm otelcol
python3 experiments/telemetry/verify.py .blood-toolchain/blood ./otelcol
```

The script reads what the collector received:

- One request is one trace through both instances, and its log line carries the same IDs. `X-Request-Id` in the answer is the ID of the span.
- Names and attributes follow the [HTTP conventions](https://opentelemetry.io/docs/specs/semconv/http/) of OpenTelemetry, such as `GET /greetings/{id}` and `http.response.status_code`. An unknown path is never sent, because it can hold personal data.
- Requests keep working while the collector is stopped. The log says so once, and again when sending works, with the number of spans and log lines that were lost.
- SIGTERM sends the rest before the process ends. If the collector accepts but never answers, that took 5 seconds.

## Settings

The [standard variables](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) apply, such as `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`. Without `OTEL_EXPORTER_OTLP_ENDPOINT`, nothing is recorded. Messages go over HTTP, not gRPC.

## What it costs

`GET /people/1` with 2 server threads and 16 connections, six rounds of 3 seconds each on 4 cores that the load generator and the collector share. Each value is the range over the rounds:

| Collector | Requests per second | CPU per request | 99 % within | Memory |
|---|---|---|---|---|
| Not configured | 111,000 to 142,000 | 13.7 to 15.3 µs | 0.24 to 0.35 ms | 4 to 5 MB |
| Running, no span lost | 100,000 to 109,000 | 15.6 to 16.5 µs | 0.96 to 1.19 ms | 13 to 15 MB |
| Stopped, all spans lost | 117,000 to 128,000 | 14.4 to 15.4 µs | 0.29 to 0.40 ms | 13 to 16 MB |

So a span cost about 2 µs of CPU time, sending included. Every run also wrote its JSON log. Repeat it on Linux with [wrk](https://github.com/wg/wrk):

```sh
python3 experiments/telemetry/measure.py .blood-toolchain/blood ./otelcol
```

## Limits

- At most 8,192 spans and as many log lines wait. What does not fit, or cannot be sent, is dropped and counted.
- Only log lines that the layer to the left of `Recorded` accepts are sent, so its level applies to both.
- Every request is recorded, unless its caller sends a `traceparent` that says it is not sampled. To keep only a part, sample in the collector. `OTEL_TRACES_SAMPLER` has no effect.
- Spans of calls do not name the other service, because its address can hold personal data.
