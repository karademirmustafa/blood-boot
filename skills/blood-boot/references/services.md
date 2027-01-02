# Call another service

Follow this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/service-call), which a test runs against a slow and a stopped service.

- Use `http.Client` with the layers `boot.web.Traced, http.Client.Retry(...)`, in this order. `Traced` logs each attempt and passes the trace ID on. Do not set `traceparent` yourself, and leave `Traced` out for services you do not run.
- Set `with_timeout` on each request and `deadline_ms` for all attempts. The defaults wait up to 60 seconds for each attempt, and the thread handles nothing else meanwhile. With `boot.web.serve`, that also holds up `/healthz`.
- `Retry` repeats a GET, PUT or DELETE, but not a POST. Keep it so, unless the other service recognizes a repeated request.
- Answer 503 when the other service does not answer, and do not pass its error text on.
