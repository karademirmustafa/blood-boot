# Blood Boot

An experimental backend framework for [Blood](https://github.com/anomalyco/blood), built from independent modules, that helps people and coding agents change an API with fewer mistakes and less context.

**Status** · [0.1.0](CHANGELOG.md) is the first version with [a promise](docs/VERSIONS.md): names stay the same within 0.1.x. Blood itself is still pre-alpha, and some parts that larger services need [are missing](research/COMPANIES.md).

## Goals

- Fast development, with every change verified by the compiler and independent tests.
- Good runtime performance, backed by measurements that anyone can repeat.
- Deployment as one small binary or container.
- Services that deploy and scale on their own, independent of any web frontend, and modules you can use one at a time.
- Code and tools that let a coding agent make a correct change with little context.

## First experiment

Add address management to an existing customer API. Check validation, permissions, persistence and compatibility with independent tests. Compare the work against raw Blood and an existing framework before committing to a larger API.

## Explore the project

- [Modules](packages/README.md) are the parts of the framework that exist today.
- [Usage guide](docs/guide/README.md) explains what each part is for and builds a first API.
- [Developer experience](docs/EXPERIENCE.md) describes the first five minutes.
- [Blood Boot and Moskito](research/MOSKITO.md) lists which features each one has, and what we are missing.
- [Features of other frameworks and Blood Boot](research/SPRING-BOOT.md) lists what exists, what comes first, what follows as an extra and what we leave out.
- [Use in a company](research/COMPANIES.md) says what a company would find today, what is missing and what speaks against it.
- [One task, three ways](experiments/addresses/README.md) compares plain Blood, Blood Boot and Moskito.
- [The same API in Spring Boot](experiments/spring-boot/README.md) compares start, memory, speed, builds and image size.
- [What a change costs a coding agent](experiments/agent-tokens/README.md) counts tokens for three tasks, here and in Spring Boot.
- [The same API in Go, Rust, .NET, Node.js and Python](experiments/languages/README.md) compares speed, memory and builds, also with plain Blood.
- [Two instances, one PostgreSQL](experiments/postgres/README.md) shows several copies of one app on one database.
- [Change a table while both versions serve](experiments/schema-change/README.md) adds a required column without a failed request.
- [Work in the background, on several instances](experiments/scheduled-jobs/README.md) runs scheduled and queued work once, also when the working instance dies.
- [Tokens of an identity provider](experiments/identity-provider/README.md) lets users sign in with a service such as Auth0 or Keycloak.
- [Every layer in one app](experiments/layers/README.md) has interceptors, mappers, rules, data access and errors, each in its own file. The [guide](docs/guide/layers.md) lists their names in Spring Boot.
- [Queries that the compiler checks](experiments/queries/README.md) refuses a wrong column or type, and shows what that costs.
- [One service calls another](experiments/service-call/README.md) shows time limits, retries and one trace across both.
- [Traces, logs and metrics in one place](experiments/telemetry/README.md) sends all three to an OpenTelemetry collector and measures the cost.
- [Kubernetes](experiments/kubernetes/README.md) runs the template and replaces its version under load.
- [A client in another language](experiments/openapi/README.md) generates one from the service's OpenAPI document.
- [How long a change takes](experiments/build-latency/README.md) times checks, tests and builds after an edit.
- [Which code a change breaks](experiments/change-impact/README.md) compares the compiler's list of users with what really breaks.
- [Raw Blood HTTP reference](experiments/http/README.md) is the working baseline.
- [Veinlet](https://github.com/karademirmustafa/veinlet) is a separate project for web pages that call a backend like this one.
- [Decision 1](docs/decisions/0001-independent-framework.md) explains why Blood Boot is independent and what the first milestone contains.
- [Proposal 2](docs/decisions/0002-providers.md) describes optional parts as packages of their own.
- [Engineering workflow](docs/OPERATIONS.md) explains how to pick, measure and review a change.
- [Contribution guide](CONTRIBUTING.md) covers reporting a problem, setting up a checkout and opening a pull request.

## Use it with a coding agent

The [Blood Boot skill](skills/blood-boot/SKILL.md) teaches an agent to start an API, add an endpoint, test it and deploy it. It follows the open [Agent Skills](https://agentskills.io) format, which Codex, Claude Code, Gemini CLI, Cursor, GitHub Copilot and others read:

```sh
npx skills add karademirmustafa/blood-boot
```

That command needs Node.js 22.20 or newer. Without it, copy `skills/blood-boot` into `.agents/skills/` of your project, or into `.claude/skills/` for Claude Code.

## Check the starter

You need Clang 16 or newer (18 or newer on Linux arm64, Apple Clang 17 or newer on a Mac). Run these commands from the repository root.

```sh
sh tools/install-blood.sh .blood-toolchain
(cd tools/checks && ../../.blood-toolchain/blood run -- files)
```

The first one downloads the pinned Blood compiler. The second one checks the task list, the agent files and the documentation. It does not test the modules or measure performance.

## License

Blood Boot is licensed under the [MIT License](LICENSE). Contributions are accepted under the same license.
