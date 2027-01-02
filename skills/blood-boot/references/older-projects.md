# Projects made with an older `boot new`

Commit first, then take over what you need. Compare with a new project from `boot new`.

- `AGENTS.md`: copy it from a new project.
- Rules on fields: add `Dep { name: "rules", source: .Git { url: "https://github.com/karademirmustafa/blood-rules.git", branch: "main" } }` to `app/package.blood`, with the same branch that `boot.data` uses, and run `blood pkg lock`.
- The wrong field of JSON that does not fit, in `errors`: add `boot.data.BadJson` directly after `Api.Http.App`, in `main` and in the tests.
- SQL errors of PostgreSQL in the log: use `layer Said` from `app/database.blood` of the template, and `Said, boot.data.Explained` in place of `boot.data.Logged`.
