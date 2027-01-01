# Serve plaintext and JSON with raw Blood

This is the baseline that Blood Boot is compared with. It uses only Blood 0.0.30 and its official `http` package. `package.lock` pins that package to the release commit.

Install the [pinned toolchain](../toolchain/README.md), then run from `experiments/http`:

```sh
../../.blood-toolchain/blood run -- 8080
```

```console
$ curl -i http://127.0.0.1:8080/json
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 27

{"message":"Hello, World!"}
```

Blood also sends a `Date` header. `/plaintext` returns `Hello, World!`. Ctrl-C stops the server after open requests finish.

## Check it

From the repository root:

```sh
python3 experiments/http/verify.py .blood-toolchain/blood
```

The script builds the server, sends real requests over one connection and compares status, body and headers. It covers both fixtures, `HEAD`, an unknown path, a wrong method and a clean stop on SIGTERM. It makes no performance claim.

## What we learned

- `http.Response.json` encodes the value itself. Passing it an already encoded string returns status 200 with a quoted string as the body. Checking only the status would miss that.
- Upstream already provides routing, 404 and 405 answers, JSON and graceful shutdown. Blood Boot should reuse them.
- The published `v0.0.30` API uses `http.serve`. The upstream development branch documents `http.server.serve`, so read the guide that ships with the pinned compiler.

After a toolchain upgrade, change `toolchain` in `package.blood` and run `blood pkg update` here.
