# Run a page and an API as separate services

Veinlet is the working name for the web side of Blood Boot. This experiment asks what it should add, using an address list. The page and the API are built, deployed, scaled and stopped on their own. They share one small contract.

The page builds on [blood-web](https://github.com/anomalyco/blood-web), the Blood team's own experimental web framework, pinned to one commit. Nothing from it is copied or rewritten here. The API does not use it, although a build in this workspace downloads it because both share one lock file.

| Package | Holds | Depends on |
|---|---|---|
| `contract` | Path, types, errors and the validation rule | Nothing |
| `api` | An ordinary `http.App` and the SQL | `contract` |
| `page` | The form, the list and the server that delivers them | `contract`, blood-web |

The browser calls the API directly, so the page's server never waits for it and keeps running when the API is down.

## Run it

Install the [pinned toolchain](../toolchain/README.md). The browser part also needs `wasm-ld`: `sudo apt install clang lld` on Ubuntu, `brew install llvm lld` on macOS. Then run from `experiments/web`:

```sh
python3 dev.py ../../.blood-toolchain/blood
```

Open <http://localhost:8080>. After each save, `dev.py` tests, rebuilds and restarts only the service that changed, or both for a change in `contract`. If a test or a build fails, it prints the error and the last good version keeps running. Reload the page to see a change.

On a 4-core Linux container, the changed service answered again about 2 s after a page or API change and 5 s after a contract change, tests included.

## Deploy it

Each service is one image. Run from the repository root:

```sh
docker build -f experiments/web/Dockerfile --target api -t address-api .
docker build -f experiments/web/Dockerfile --target page -t address-page .
docker run -p 8081:8080 -e WEB_ORIGIN=http://localhost:8080 -v addresses:/app/data address-api
docker run -p 8080:8080 -e API_URL=http://localhost:8081 address-page
```

| Variable | Service | Meaning |
|---|---|---|
| `PORT` | Both | Port to listen on. 8080 in an image. Without one, the page uses 8080 and the API 8081. |
| `API_URL` | Page | Origin of the API as the browser sees it |
| `WEB_ORIGIN` | API | The only website whose pages may use the API from a browser |
| `DATABASE_PATH` | API | SQLite file |

Both answer `GET /healthz` and stop cleanly on SIGTERM. The page keeps no state, so it can run in any number of copies. The API can not yet: SQLite is a single file. A shared database such as PostgreSQL has to replace it first.

## Change it

| To change | Edit | The compiler or a test then points at |
|---|---|---|
| A rule or an error | `contract/contract.blood` | Every `match` that misses the new error |
| A field | `contract/contract.blood` | The API and the page code that builds it |
| What is stored | `api/store.blood` | `api/server.blood` |
| What is shown | `page/page.blood` | The tests in the same file |

Old and new versions run side by side during a deployment. Only add optional fields and new errors to version 1 of the contract, and deploy the API first. An older page ignores a new field and shows a general message for an error it does not know. Both cases have a test. Anything else needs a version 2 path.

## Check it

From the repository root:

```sh
python3 experiments/web/verify.py .blood-toolchain/blood
```

It runs the tests, builds both services and sends real requests. It starts the page without the API and the API without the page. `test_dev.py` checks `dev.py` in the same way. It does not drive a browser and makes no speed claim.

## What we learned

- blood-web already covers rendering, typed requests and the browser runtime. Veinlet should not repeat them.
- The start-up code is the same in both services: port, address, health check and clean stop. That is a concrete job for a Blood Boot starter.
- During a page update, a browser can get the HTML of one version and the WebAssembly of the other. File names that contain a hash would prevent that. They are not built here.
- The page needs its own line to let the browser call another origin. The framework assumes one server for both.
