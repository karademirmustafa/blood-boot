# What a change costs a coding agent

An agent pays in tokens for everything it reads and writes. We gave agents the same [tasks](tasks) in a new Blood Boot project and in a small [Spring Boot project](spring) with the same API, and counted.

**Result** · A new project now explains itself in `AGENTS.md`. With it, a task that the guide was not written for takes about 13,000 tokens, and 15,000 in Spring Boot. Both are level at this size of a measurement. Before the guide, three other tasks took 96,000 tokens together in Blood Boot and 40,000 in Spring Boot.

| [share](tasks/share.md), which the guide was not written for | First run | Second run | Tool calls |
|---|---|---|---|
| Blood Boot with `AGENTS.md` | 13,500 | 12,800 | 5 and 3 |
| Spring Boot | 15,200 | 14,500 | 3 and 4 |

We found out what was missing with three tasks, then wrote `AGENTS.md`, and ran the same three again. Its examples are close to what they ask for, so the gain here is larger than for other work:

| The agent had | [archive](tasks/archive.md) | [projects](tasks/projects.md) | [merge](tasks/merge.md) | Together | Tool calls |
|---|---|---|---|---|---|
| A new project, as it was | 17,400 | 47,700 | 30,600 | 95,700 | 30 |
| The same and our skill of 42 KB | 26,900 | 37,600 | 36,800 | 101,300 | 26 |
| A project with `AGENTS.md`, first run | 10,300 | 16,700 | 13,600 | 40,700 | 14 |
| Second run | 10,500 | 17,700 | 15,400 | 43,600 | 16 |
| Spring Boot, first run | 11,400 | 15,600 | 12,600 | 39,600 | 10 |
| Second run | 10,000 | 17,500 | 12,800 | 40,300 | 11 |

Every project passed all checks: 23 for archive, 29 for projects, 26 for merge and 31 for share. Each number is one run. Measured on 2027-01-02.

## What cost the most

- **The skill was too long.** The agents' tool cut it off after about 20 KB, so they read half of it and then searched the sources. It is now 12 KB and names one file per subject.
- **A new project said nothing about itself.** The agents read the modules to find out how to answer 409 or write a transaction. `AGENTS.md` shows both, next to the files and the commands.
- **A missing field did not name itself in `errors`.** The agents that noticed it wrote a layer of their own. `boot.data.BadJson` does that now.
- **`boot add` refused `min=1` on a text**, although every text has that rule. It accepts it now.

## How it was measured

- Each run was a new Claude Code agent with the model Sonnet, one task and no help. It had to finish with passing tests and a build. It did not know [check.sh](check.sh), which then sent requests to the built program.
- Tokens are what Claude Code reports for the agent at its end, minus what it reports for an agent that only runs `true`: 59,300 for the three tasks and 58,500 for `share`. They say how much an agent read and wrote. They are not a price, because each tool call sends the earlier text again.

## What this does not show

- Four small tasks, one model and one or two runs. Differences of a few thousand tokens mean nothing here.
- `share` has no run without the guide, so it shows the distance to Spring Boot and not the gain.
- After the three tasks and before `share`, we corrected a few lines of the guide.
- The Spring Boot project has no guide. Spring Boot has more in its favor in turn: the model knows it from many public projects.
- The agents with `AGENTS.md` did not have the skill. We did not measure the shorter skill on its own.
- Codex, Gemini and others read `AGENTS.md` too, but were not measured.

## Repeat it

Make a project with `boot new`, or copy [spring](spring), and give an agent the text of one task. Build the result and check it, with an unchanged and built project as the last argument:

```sh
./check.sh boot archive path/to/result path/to/unchanged   # expects the program `server` in both
./check.sh spring archive path/to/result path/to/unchanged # expects target/notes.jar in both
```
