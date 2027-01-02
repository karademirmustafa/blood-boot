# Use Blood Boot

Blood Boot has modules for the layers of an API, and a command line tool that starts projects and writes new resources. Names stay the same [within 0.1.x](../VERSIONS.md).

Start with [Build your first API](first-api.md). It goes from a clean checkout to a tested API with a login and a database. If you know Spring Boot, [Find each layer](layers.md) lists the counterpart of each part.

## What each part is for

| Part | Use it to | Status |
|---|---|---|
| [Modules](../../packages/README.md) | Add serving, login, database errors and API descriptions to a Blood service, one at a time | Available |
| [`boot new`](../../skills/blood-boot/SKILL.md#start-a-project) | Start a project on SQLite or PostgreSQL | Available |
| [`boot add`, `boot extend` and `boot remove`](../../skills/blood-boot/SKILL.md#add-a-resource) | Write a table, its API and its tests with one command, add fields later, or remove them | Available |
| [Skill for coding agents](../../README.md#use-it-with-a-coding-agent) | Teach an agent all of this | Available |
| [Pinned toolchain](../../experiments/toolchain/README.md) | Install one exact Blood release and prove that it builds the same binary twice | Available |
| [Comparison of Blood backends](../../research/ALTERNATIVES.md) | Decide between plain Blood, Moskito and Plasma | Available |
| [Released versions](../../CHANGELOG.md) | Depend on a version number instead of the newest `main` | Available |

## How the backend and the web side relate

The web side is a project of its own, [Veinlet](https://github.com/karademirmustafa/veinlet). You can use either one alone, and neither has to be released with the other. When a page calls an API, the two agree only on paths, types and errors.

## What these guides promise

CI runs every command of [Build your first API](first-api.md) after the installation and compares the output with the page. It also tests the app that [Find each layer](layers.md) quotes. Planned parts are marked as planned and have no instructions. Blood is pre-alpha, so expect a guide to change when the pinned version does.
