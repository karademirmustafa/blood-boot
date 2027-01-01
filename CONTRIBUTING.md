# Contribute a small, testable change

Start with one ready issue. Verify its acceptance criteria, then use a separate branch. Avoid unrelated formatting. Read [the workflow](docs/OPERATIONS.md) and [the writing guide](docs/EXPERIENCE.md).

## Verify a clean checkout

Use Git and Python 3.9 or newer. From the project root run:

```sh
python3 tools/queue.py
python3 tools/check.py --self-test
python3 tools/test_cloud.py
python3 tools/measure.py --base . --suite smoke
```

The last command compares a checkout to itself for a smoke test. Use a separate checkout of the baseline commit for meaningful comparisons. The starter measures Python CLI startup only. Add product-specific tests and results for any Blood change. Record the exact compiler version and platform class.

## Submit

Use a Conventional Commit title. Link the issue and list commands, behavior, risks and performance deltas. Include an example for public API changes. Confirm review findings on the exact commit. Keep secrets, private paths and unrelated details out of patches and logs. Report security concerns privately to the repository maintainer.
