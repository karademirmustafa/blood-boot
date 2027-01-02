# A client in another language

`boot.describe.openapi` turns the declaration of a service into an [OpenAPI](https://spec.openapis.org/oas/v3.1.0.html) 3.1 document. Other languages can generate a client from it, and API tools can read it. [main.blood](app/main.blood) has all of it.

## Check it

From the repository root, with the [pinned toolchain](../toolchain/README.md) and Python 3.11 or newer:

```sh
python3 experiments/openapi/verify.py .blood-toolchain/blood
```

The script installs the packages in [requirements.txt](requirements.txt) from PyPI into a temporary folder. Then it

1. prints the document with `app openapi`, which needs no settings and no database,
2. checks it with [openapi-spec-validator](https://github.com/python-openapi/openapi-spec-validator),
3. generates a Python client with [openapi-python-client](https://github.com/openapi-generators/openapi-python-client) and treats its warnings as errors,
4. creates, lists, reads and deletes tasks with that client on the running service, and checks the answers 401, 404 and 422.

## What it adds

Blood's own `ApiContract.openapi` lists only paths, methods and the status of success. This one also has:

| In the service | In the document |
|---|---|
| Parameters in the path, query, headers and cookies | `parameters`. A query struct becomes one for each field, with its default. |
| `Authorization` header | A bearer token under `security`, because OpenAPI ignores a parameter with that name |
| Body, form and answer | The JSON Schema of the type, by its full name. `Task.Input` and `Comment.Input` stay apart. |
| Failures after `fails` | Their statuses, read from `http.Status` |

`@derive(boot.describe.Typed)` reads the types from the service, so there is no second list to keep up to date. If a type has no schema, the project does not compile, and the compiler names the type.

## Limits

- Failures have a status but no description of their body. That includes the list of wrong fields from `boot.data.checked`, which is JSON.
- `default` stands for every other answer: `http.Answered`, failures that carry data, and what Blood or a layer refuses before the operation runs, such as 400, 413 or 429.
- An `Authorization` header is described as a required bearer token, or an optional one if the operation says `public: true`. Without the header, an operation is described as open until another one is public. With `boot.auth.Guard` it is not, so declare the header on every operation there.
- `http.With` answers with a status of its own, such as 200 from `With.ok`. The document has the status of the route, so keep the two equal.
- The fields of a query struct and the values of an enum have the names of their JSON form. Names set only with `@http.Query(name: ...)` or `@http.ParamValue(name: ...)` are missing.
- Integers have no `format`. Check that your generator uses 64 bits for `i64` and `u64`.
- OpenAPI ignores header parameters called `Accept` and `Content-Type`. A body that the operation reads itself, through `@http.request`, is missing.
- Rules on fields are in the document once you name the type, as in `Notes.types().ruled<Note.Input>("Note.Input")?`. Rules with `valid` or `also`, and rules in the code, are not.
- `GET /files/*path`, CONNECT and QUERY have no form in OpenAPI 3.1, so `openapi` fails and names the operation.
- The types of a service behind `@http.mount` are added by hand, with `mounted`. If they are missing, `openapi` fails too. It also fails if two different types or operations would get the same name, for example when one service is mounted twice. Parameters in the path of a mount are described as text.
- One validator and one generator were tried.
