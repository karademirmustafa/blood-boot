# Share one contract between page and server

Veinlet is the working name for the web side of Blood Boot. This experiment asks what it should add, using an address list: a form in the browser, an API and a SQLite table.

It builds on [blood-web](https://github.com/anomalyco/blood-web), the Blood team's own experimental web framework, pinned to one commit. Nothing from it is copied or rewritten here.

## Run it

Install the [pinned toolchain](../toolchain/README.md). The browser part also needs `wasm-ld`: `sudo apt install clang lld` on Ubuntu, `brew install llvm lld` on macOS. Then run from `experiments/web`:

```sh
../../.blood-toolchain/blood build address_book.bw_call -o target/page.wasm \
  --emit cdylib --target wasm32-unknown-unknown --opt z --lto full
../../.blood-toolchain/blood run -- 8080
```

Open <http://localhost:8080>. The steps are the same on a laptop and in a cloud container, but the server only answers on the machine it runs on. To open it from elsewhere, forward the port and keep the `Host` header. Addresses are kept in `addresses.db`.

## How it fits together

| File | Runs in | Role |
|---|---|---|
| `contract.blood` | Both | Types, endpoints, errors and the validation rule |
| `page.blood` | Both | Form and list, rendered first on the server |
| `server.blood` | Server | An ordinary `http.App`, like any Blood backend |
| `store.blood` | Server | SQL |

Rename a field in the contract and both sides stop compiling. The browser runs `check` before it sends anything. The server runs the same function again, because other clients can skip the page.

## Check it

From the repository root:

```sh
python3 experiments/web/verify.py .blood-toolchain/blood
```

It runs the page tests, builds both parts and sends real requests: an add, a duplicate (409), a missing street (422), the list, the page, and the script and WebAssembly file it links to. It does not drive a browser and makes no speed claim.

## What we learned

- blood-web already covers rendering, typed requests and the browser runtime. Veinlet should not repeat them.
- Routes are still written twice, once in the contract and once in `routes`, and a mismatch only shows up at run time. Generating the server's routes from the contract is a concrete gap to try next.
- Without WebAssembly the list is readable, but the form does not save.
