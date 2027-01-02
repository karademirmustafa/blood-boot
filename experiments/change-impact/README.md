# Which code a change breaks

Before changing a definition, an agent should see what depends on it without reading every file. This trial checks how far `blood show --callers` can be trusted.

**Result** · Use `blood show --callers --all`. It listed all 61 definitions that the changes broke. Without `--all` it missed 7.

| Project | Changed | Broken | Listed directly | Of those broken | Listed with `--all` | Of those broken |
|---|---|---|---|---|---|---|
| API with two resources | 13 | 20 | 20 | 16 | 46 | 20 |
| Modules in `packages/` | 28 | 41 | 38 | 38 | 63 | 41 |
| Together | 41 | 61 | 58 | 54 | 109 | 61 |

The script changes one definition at a time. A function gets one more parameter, and everything else gets a new name. It counts a definition as broken when `blood check --all-errors` reports an error in it. Measured with Blood 0.0.30.

The 7 misses are uses through something in between:

- A test that provides the layer `Tokens` breaks with the function `boot.auth.parse`, which only the layer calls.
- `main` and the tests break with the service `Api`, whose name they use as `Api.Http.App`. The compiler generates that part.

`--all` also lists what depends on a caller, with the distance as `depth`. About half of it did not break here, so start with depth 1 and let `blood check` name the rest after the change.

## Run it

It takes about 3 minutes and needs the [pinned toolchain](../toolchain/README.md):

```sh
python3 experiments/change-impact/measure.py .blood-toolchain/blood
```

## Limits

- Two small projects. The pinned compiler may stop before it has found every error, so a few listed definitions may count as not broken although they are.
- Generated code without a line in a file is not counted.
- Only code is covered. A table name inside SQL text, an API path and a client in another repository do not appear in the list. Tests must catch those.
- A change that still compiles, such as a different sort order, breaks nothing in this count.
