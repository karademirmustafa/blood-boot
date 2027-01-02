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

- Failures have a status but no description of their body. That includes the list of wrong fields from `boot.data.Problems`, which is JSON.
- `default` stands for every other answer: `http.Answered`, failures that carry data, and what Blood or a layer refuses before the operation runs, such as 400, 413 or 429.
- Every `Authorization` header is described as a required bearer token.
- The fields of a query struct have the names of its JSON form. A name set only with `@http.Query(name: ...)` is missing.
- Rules that the code checks, such as a maximum length, are not in the document.
- `GET /files/*path`, CONNECT and QUERY have no form in OpenAPI 3.1, so `openapi` fails and names the operation.
- The types of a service behind `@http.mount` are added by hand, with `mounted`. If they are missing, `openapi` fails too.
- One validator and one generator were tried.
