# Traces, logs and metrics in one place

Two instances of a small service call each other and send what happened to an [OpenTelemetry](https://opentelemetry.io/) collector over OTLP. From there it can go to any backend that the collector supports. [main.blood](app/main.blood) has all of it: `boot.otel`, `boot.metrics`, and `Logged` and `Traced` of `boot.web`.

## Check it

Take the collector out of its official image, then run the [trial](../../tools/trials/telemetry.blood) from the repository root with the [pinned toolchain](../toolchain/README.md):

```sh
docker create --name otelcol otel/opentelemetry-collector:0.167.0
docker cp otelcol:/otelcol . && docker rm otelcol
(cd tools/trials && OTELCOL=$PWD/../../otelcol PATH=$PWD/../../.blood-toolchain:$PATH blood run -- telemetry)
```

The trial reads what the collector received:

- One request is one trace through both instances, and its log line carries the same IDs. `X-Request-Id` in the answer is the ID of the span.
- Names and attributes follow the [HTTP conventions](https://opentelemetry.io/docs/specs/semconv/http/) of OpenTelemetry, such as `GET /greetings/{id}` and `http.response.status_code`. An unknown path is never sent, because it can hold personal data.
- Requests keep working while the collector is stopped. The log says so once for each kind, and again when sending works, with the number of spans and log lines that were lost. Those that the collector refuses count too.
- SIGTERM sends the rest before the process ends. With a slow collector this takes at most 10 seconds: no message starts after 5, and none takes longer than 5. What is left is counted as lost.
- A service that accepts only traces gets them, also at the end.

## Settings

The [standard variables](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) apply, such as `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`. Without `OTEL_EXPORTER_OTLP_ENDPOINT`, nothing is recorded. Messages go over HTTP, not gRPC.

## What it costs

`GET /people/1` with 2 server threads and 16 connections, six rounds of 3 seconds each on 4 cores that the load generator and the collector share. Each value is the range over the rounds:

| Collector | Requests per second | CPU per request | 99 % within | Memory |
|---|---|---|---|---|
| Not configured | 125,000 to 140,000 | 13.6 to 14.2 µs | 0.23 to 0.35 ms | 5 MB |
| Running, no span lost | 104,000 to 112,000 | 15.6 to 16.4 µs | 0.91 to 1.23 ms | 11 to 15 MB |
| Stopped, all spans lost | 121,000 to 134,000 | 14.5 to 15.3 µs | 0.25 to 0.52 ms | 16 to 18 MB |

So a span cost 1 to 3 µs of CPU time, sending included. The request writes no log line of its own, and 3 seconds are too short for the metrics, so neither is part of the cost. Every run also wrote its JSON log to a file. Repeat it on Linux with [wrk](https://github.com/wg/wrk):

```sh
(cd tools/trials && OTELCOL=$PWD/../../otelcol PATH=$PWD/../../.blood-toolchain:$PATH blood run -- telemetry-cost)
```

## Limits

- At most 8,192 spans and as many log lines wait. What does not fit, or cannot be sent, is dropped and counted.
- Only log lines that the layer to the left of `Recorded` accepts are sent, so its level applies to both.
- Every request is recorded, unless its caller sends a `traceparent` that says it is not sampled. The log lines of such a request are still sent. To keep only a part, sample in the collector. `OTEL_TRACES_SAMPLER` has no effect.
- Spans of calls do not name the other service, because its address can hold personal data.
