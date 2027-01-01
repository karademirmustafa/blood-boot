# Use Blood Boot

Blood Boot is at the feasibility stage. There is no framework to install yet. What you can use today is a pinned Blood compiler and a small, tested HTTP service to build on.

Start with [Build your first API](first-api.md). It goes from a clean checkout to a tested endpoint.

## What each part is for

| Part | Use it to | Status |
|---|---|---|
| [Pinned toolchain](../../experiments/toolchain/README.md) | Install one exact Blood release and prove that it builds the same binary twice | Available |
| [HTTP reference](../../experiments/http/README.md) | Start a service with routing, JSON and a clean stop | Available |
| [Comparison of Blood backends](../../research/ALTERNATIVES.md) | Decide between plain Blood, Moskito and Plasma today | Available |
| Page and API as separate services | Run a browser page and an API that deploy and scale on their own | [In review](https://github.com/karademirmustafa/blood-boot/pull/61) |
| Blood Boot starters | Get configuration, a database and health checks without repeating the setup | Planned, after the [investment decision](https://github.com/karademirmustafa/blood-boot/issues/53) |

If you need a fuller backend framework now, read the comparison first. Moskito already has generators and migrations, but it is alpha and uses an older compiler.

## How the backend and the web side relate

They are independent. You can use either one alone, and neither has to be released with the other. When a page calls an API, the two agree only on paths, types and errors.

## What these guides promise

Every command and output in a guide was run on Linux x86-64 with the pinned compiler before it was merged. Planned parts are marked as planned and have no instructions. Blood is pre-alpha, so expect a guide to change when the pinned version does.
