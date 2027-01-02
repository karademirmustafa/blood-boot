# Which code a change breaks

Before changing a definition, an agent should see what depends on it without reading every file. This trial checks how far `blood show --callers` can be trusted.

**Result** · Use `blood show --callers --all`. It listed all 79 definitions that the changes broke. Without `--all` it listed 72.

| Project | Changed | Broken | Listed directly | Of those broken | Listed with `--all` | Of those broken |
|---|---|---|---|---|---|---|
| API with two resources | 15 | 26 | 26 | 22 | 52 | 26 |
| Modules in `packages/` | 35 | 53 | 50 | 50 | 77 | 53 |
| Together | 50 | 79 | 76 | 72 | 129 | 79 |

The script changes one definition at a time: 16 functions, 16 structs, 8 layers, 4 services, 3 enums and 3 constants. A function gets one more parameter, and the others get a new name. A definition counts as broken when `blood check --all-errors` reports an error in it. One run with Blood 0.0.30.

The other 7 break through something in between:

- Five use a name that the compiler generates. `main` and two tests use the service `Api` as `Api.Http.App`. In the same way, `Api` uses `Tasks`, and a test uses `Notes`.
- Two do not use the definition at all. They are tests that provide the layer `Tokens`, which calls the broken function `boot.auth.parse`.

`--all` also lists what depends on a caller, with the distance as `depth`. About 40% of it did not break here, so start with depth 1 and let `blood check` name the rest after the change.

## Run it

It takes 3 to 4 minutes and needs the [pinned toolchain](../toolchain/README.md):

```sh
python3 experiments/change-impact/measure.py .blood-toolchain/blood
```

## Limits

- Fields, variants, methods, implementations and `main` are not changed.
- Both lists come from the same compiler, so a use that neither reports stays hidden.
- Two small projects. The pinned compiler may stop before it has found every error, so a few listed definitions may count as not broken although they are.
- Generated code without a line in a file is not counted.
- Only code is covered. A table name inside SQL text, an API path and a client in another repository do not appear in the list. Tests must catch those.
- A change that still compiles, such as a different sort order, breaks nothing in this count.
