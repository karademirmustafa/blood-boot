# One service calls another

A small service greets people whose names belong to another service. It shows what its own callers get while the other one is slow, refuses or is stopped. [main.blood](app/main.blood) has all of it: `http.Client` from Blood's `http` package, its `Retry` layer and `boot.web.Traced`.

## Check it

From the repository root, with the [pinned toolchain](../toolchain/README.md):

```sh
(cd tools/trials && PATH="$PWD/../../.blood-toolchain:$PATH" blood run -- service-call)
```

The trial plays the other service and counts the requests it gets.

| The other service | GET | POST |
|---|---|---|
| Answers | 200 after one attempt | |
| Does not know the person | 404 after one attempt | |
| Refuses once with 503 | 200 after two attempts | 503 after one attempt |
| Refuses always | 503 after three attempts | |
| Breaks off in the middle of its answer | 503 after one attempt | |
| Takes two seconds | 503 after three attempts, in about 1 s | 503 after one attempt, in 0.3 s |
| Is stopped | 503 in about 0.1 s | |
| Is back | 200 | |

A POST is not repeated, because it could have worked although its answer was lost.

## One trace

`boot.web.Logged` continues the `traceparent` of a caller, and `boot.web.Traced` sends one with each attempt. In the JSON log, both services write the same `trace_id`, and the `parent_id` of a line names the step that caused it. The trial checks that chain.

`Traced` logs a call until the headers of the answer arrive. If the body then breaks off, the log still says 200 for the call, and 503 for the request. `Retry` does not repeat such a call either.

## Limits

A thread waits for the other service and handles no other request meanwhile. With 2 threads, we let 8 clients ask for greetings without a pause while the other service took two seconds. `/healthz` still answered 659 calls in 7 seconds, each within 6 ms. Requests that need a thread wait for one, so set `THREADS` to the number of calls that may wait at once.

- Keep time limits short, because each waiting call keeps a thread.
- Nothing stops calling a service that keeps failing. Each request tries again until its time is up.
- `allow_http` and `allow_private_ips` are on, because services in one private network often talk without TLS. Leave both off for addresses on the internet, and never build the address from user input.
