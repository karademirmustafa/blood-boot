# What a version promises

Starts with 0.1.0. Versions before it, such as 0.1.0-alpha.1, promise nothing.

| You move | What to expect |
|---|---|
| From 0.1.0 to 0.1.1 | Your project compiles and behaves as before, apart from the bug that was fixed. Update and run your tests. |
| From 0.1 to 0.2 | Names and behavior can change. The [changelog](../CHANGELOG.md) has the steps, followed in a project of the last release before we publish. |

Each release names the version of Blood that it needs. Another version of Blood can change your own code too, so within 0.1.x we change it only if a security fix needs it, and the changelog says so.

**What counts** · The public names, settings and HTTP answers of `packages/` and `providers/`, the tables that they create, and the commands of `boot`. The text of log lines and the files that `boot new` writes can change at any time. Your project keeps the files it has.

## Fixes

Fixes, also for security, go into a new release of the newest version only. When 0.2.0 is out, 0.1 gets none. The [security policy](../SECURITY.md) says how to report a vulnerability in private. The fix is published together with an advisory on GitHub and a note in the changelog. Watch the repository with **Custom**, then **Releases** and **Security alerts**, to hear of both.

## What we do not promise

- A time within which a problem is answered or fixed. One maintainer does this.
- A second person who can release.
- Support for a version after the next one is out.
