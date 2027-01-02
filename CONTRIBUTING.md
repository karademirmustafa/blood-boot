# Contribute a small, testable change

Blood Boot is at the feasibility stage. Bug reports, reproducible measurements, documentation fixes and work on open issues are all useful now.

**License** · Blood Boot uses the [MIT License](LICENSE). Contributions are accepted under the same license.

**Conduct** · Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).

## Choose where to start

| You want to | Start here |
|---|---|
| Report something broken | [Open a bug report](https://github.com/karademirmustafa/blood-boot/issues/new?template=bug_report.yml) |
| Suggest a change | [Open a proposal](https://github.com/karademirmustafa/blood-boot/issues/new?template=proposal.yml) before writing code |
| Work on an existing task | Pick an [open issue](https://github.com/karademirmustafa/blood-boot/issues) without an assignee, comment that you want it and wait for the maintainer to assign it |
| Fix a typo or broken link | Open a pull request directly |
| Report a vulnerability | Follow the [security policy](SECURITY.md), not a public issue |

Titles such as `[BB-002]` come from the [task catalog](tools/backlog.json). Keep that prefix unchanged, because the queue uses it to recognize the task.

## Set up a clean checkout

You need Git and Python 3.9 or newer. There are no packages to install. Fork the repository and clone your fork. From its root run:

```sh
git remote add upstream https://github.com/karademirmustafa/blood-boot.git
git fetch upstream
git config core.hooksPath .githooks
git switch -c fix/short-description upstream/main
```

`core.hooksPath` turns on this repository's Git hooks, which Git never does by itself. Each commit then runs the fast checks in `.githooks`, and a message with a co-author line or a tool signature is rejected. The slow tests stay in CI.

## Branches

Blood Boot uses trunk-based development. `main` is the only long-lived branch and stays releasable.

- Start each change from the latest `main` and keep it small enough to merge within days.
- Name the branch `type/short-description` with a type from the [commit table](#write-the-commit), such as `fix/queue-retry`. If your agent's platform requires a prefix such as `claude/` or `codex/`, keep that prefix.
- Merge through a pull request only. It becomes one squashed commit on `main`.
- GitHub deletes a branch in this repository after its merge. Delete the one in your fork yourself, and start the next change on a new branch.
- Releases are `v*` tags on `main`. There are no long-lived develop or release branches.

## Verify the change

From the repository root run:

```sh
python3 tools/queue.py
python3 tools/check.py --self-test
python3 tools/test_cloud.py
python3 tools/test_docs.py
```

These take a few seconds and need no compiler. For a change to the modules, the skill, the guide or an experiment, install the pinned Blood compiler once. Delete `.blood-toolchain` first if the pinned version changed. Blood needs Clang 16 or newer (18 or newer on Linux arm64, Apple Clang 17 or newer on a Mac).

```sh
python3 tools/toolchain.py install .blood-toolchain
```

After a change in `packages/`, run the tests of the modules. After a change in `cli/`, run the same three in that folder, with `../.blood-toolchain/blood`:

```sh
.blood-toolchain/blood check
.blood-toolchain/blood lint
.blood-toolchain/blood test
```

`cli/` carries a copy of the templates in `skills/`. Renew it after you change one: `.blood-toolchain/blood run tools/embed.blood`.

Then run the test that uses what you changed the way a user does:

| You changed | Run |
|---|---|
| `packages/`, `cli/` or `skills/` | `python3 tools/test_skill.py .blood-toolchain/blood` |
| The guide, the template or `boot` | `python3 tools/test_guide.py .blood-toolchain/blood` (needs port 8080) |
| An experiment | The command in its README |

CI runs these and the PostgreSQL tests, so you do not need a database for a small change. It does not run the measurements in `experiments/build-latency` and `experiments/change-impact` or the comparisons with Moskito and with other languages.

To compare the startup time of the Python tools, measure against a separate checkout of the baseline:

```sh
git worktree add --detach ../blood-boot-base upstream/main
python3 tools/measure.py --base ../blood-boot-base --suite smoke
git worktree remove ../blood-boot-base
```

For Blood code, add your own measurement and record the exact compiler version and platform class. See the [benchmark guide](benchmarks/README.md).

## Write the commit

Use a [Conventional Commits](https://www.conventionalcommits.org/) title:

| Type | Use it for |
|---|---|
| `feat` | New behavior |
| `fix` | Corrected behavior |
| `docs` | Documentation only |
| `test` | Tests only |
| `perf` | A measured performance change |
| `chore` | Maintenance and tooling |

Leave out `Co-authored-by` lines and tool signatures. CI catches common forms in commit messages and pull request text, but read your own text too. The commit hook catches the same forms. To check existing commits:

```sh
git log --format=%B upstream/main..HEAD | python3 tools/check.py --message
```

## Open the pull request

- Change one behavior per pull request and avoid unrelated formatting.
- Link the issue and fill in the template with the commands you ran and their results.
- Include an example for public API changes.
- Keep code lean. Add a short comment only where it explains a reason the code cannot show, and remove dead or commented-out code.
- Write code, documentation and GitHub records in English. Use the [writing guide](docs/EXPERIENCE.md).
- Keep secrets, private paths and personal data out of patches and logs.

## Review and merge

`main` only accepts pull requests. GitHub enforces these rules for everyone, including the maintainer:

- The `check`, `measure` and `linux` checks pass. `linux` stands for all product tests on Linux, and skips them if no product file changed.
- Every review conversation is resolved.
- Pull requests are squashed into one commit.

Use the Conventional Commits format for the pull request title too. Editing the title or description reruns `check`.

The maintainer reviews the latest commit before merging. After a review starts, add new commits instead of force-pushing. If a pull request goes quiet, leave a comment on it.

Release tags (`v*`) cannot be moved or deleted.

The [engineering workflow](docs/OPERATIONS.md) has the full process.

## Use a coding agent

Agent-assisted changes are welcome with any tool. All of them share [AGENTS.md](AGENTS.md), so there is nothing to set up for these:

| Tool | How it loads the guide |
|---|---|
| Codex, Cursor, Antigravity, Copilot cloud agent and CLI | Reads `AGENTS.md` directly |
| Claude Code | `CLAUDE.md` imports it |
| Gemini CLI | `.gemini/settings.json` names it |
| Aider | `.aider.conf.yml` loads it |

With any other tool, ask the agent to read `AGENTS.md` first. To support a new tool, add the smallest file that points to `AGENTS.md`. Do not copy the rules.

Read, run and understand the result before you submit it. Answer review questions yourself. Pull requests nobody has checked may be closed without a full review.
