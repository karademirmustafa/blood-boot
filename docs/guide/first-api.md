# Build your first API

You will copy the HTTP reference, add an endpoint that accepts an address, and test it without opening a port. This uses plain Blood 0.0.30 and its official `http` package.

You need Git, Python 3.9 or newer, curl, and Clang 16 or newer (18 or newer on Linux arm64). The steps were tested on Linux x86-64. CI also runs the HTTP reference on Macs with Apple silicon. A Linux arm64 compiler is pinned but untested.

## 1. Install the compiler

```sh
git clone https://github.com/karademirmustafa/blood-boot.git
cd blood-boot
python3 tools/toolchain.py install .blood-toolchain
export PATH="$PWD/.blood-toolchain:$PATH"
```

The `export` lasts until you close the terminal.

## 2. Start a service

```sh
cp -r experiments/http ../first-api
cd ../first-api
blood run -- 8080
```

The first run downloads the `http` package and prints nothing when the server is ready. In a second terminal:

```console
$ curl http://127.0.0.1:8080/json
{"message":"Hello, World!"}
```

Press Ctrl-C to stop the server.

## 3. Add an endpoint

Make four edits in `main.blood`. Describe the request below `struct Message`:

```blood
@derive(std.Json)
struct NewAddress { street: str, city: str }
```

Add the route at the end of `routes`:

```blood
        b.add(.Post, "/addresses", 2)?
```

Send route 2 to its own function. Put this line above `_ =>` in `handle`:

```blood
            2 => add_address(req)
```

Write the function and its test above `pub fn main`:

```blood
fn add_address(req: http.Request) -> http.Response {
    let address = req.json<NewAddress>() catch { e => return e.answer }
    if address.street.trim().is_empty() {
        return http.Response.json(422, Message { message: "street is required" })
    }
    http.Response.json(201, address)
}

test "an address needs a street" {
    provide { Api } {
        let good = http.call(.Post, "/addresses", "", "{\"street\":\"1 Main St\",\"city\":\"Ankara\"}")
        assert good.status == 201
        let bad = http.call(.Post, "/addresses", "", "{\"street\":\" \",\"city\":\"Ankara\"}")
        assert bad.status == 422
    }
}
```

`http.call` sends a request straight to your routes, so the test needs no port and no running server.

## 4. Check it

```console
$ blood check
ok: check
$ blood test
ok listed=0 picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0
```

Start it again with `blood run -- 8080` and try a request with a missing field:

```console
$ curl -d '{"street":"1 Main St"}' http://127.0.0.1:8080/addresses
{"title":"Unprocessable Content","status":422,"detail":"invalid JSON at byte 0 in field `city`: expected str, found missing value","at":0,"field":"city","expected":"str","found":"missing value"}
```

You did not write that answer. `req.json` rejects a body that does not match the struct, so your code only checks rules that a type cannot express.

The endpoint returns the address but does not store it. The address experiment stores customers with SQLite in [raw/main.blood](../../experiments/addresses/raw/main.blood).

## 5. Build a binary

Press Ctrl-C to stop the server, then run in the same terminal:

```sh
blood build -o server
./server 8080
```

## Work in short loops

| When you want to | Run | Why |
|---|---|---|
| Know whether an edit is valid | `blood check` | Checks types without building a binary |
| Run one test | `blood test -k "needs a street"` | Runs only the tests whose name matches |
| See what a file contains | `blood map main.blood --sig` | Prints signatures instead of the whole file |
| Find who uses something before changing it | `blood show --callers add_address` | Lists each caller with its line |
| Look up a library function | `blood show --sig --docs http.call` | Shows the version you have installed |
| Learn a topic | `blood guide http` | Matches the pinned compiler. Online documentation may be newer. |

An error names the exact place and often the fix. With `address.stret` instead of `address.street`:

```console
$ blood check
[check] rejected unknown_field: no `stret` field on http_reference.NewAddress: did you mean `street`? it has `street`, `city` (http_reference.add_address) at main.blood:28:8 (expr 12)
  --> main.blood:28:8
   |
28 |     if address.stret.trim().is_empty() {
error: 1 definition(s) refused
```

## Work with a coding agent

The same commands keep an agent's context small:

- Ask it to start with `blood map FILE --sig` and `blood show`, and to open whole files only when needed.
- Give it `blood guide`. Blood is new and changes often, so a model may write syntax from another version.
- Have it write the failing test first, then run `blood check` and `blood test` after each edit.
- Name one endpoint and its expected answers per request.

We have not measured how much this saves. The [agent comparison](https://github.com/karademirmustafa/blood-boot/issues/52) will.
