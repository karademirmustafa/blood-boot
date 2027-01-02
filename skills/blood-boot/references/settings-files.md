# Settings from files

Not part of the templates. With `boot.settings`, a setting can also stand in `settings.toml`, under the same name as the environment variable, such as `PORT = 8080`. `APP_ENV=production` adds `settings.production.toml`, which wins over the first file. An environment variable wins over both, also an empty one. Keep tokens and passwords in environment variables, because the files belong into Git.

1. In `app/package.blood`, copy the line of `boot.data`, name it `boot.settings` with `path: "packages/settings"` and `caps: [.Env, .Fs, .Stdio]`. Run `blood pkg lock`.
2. In `app/main.blood`, list every name from the calls of `with_env_keys` once. On SQLite that is `const NAMES: [str; 6] = ["DATABASE_PATH", "HOST", "PORT", "API_TOKENS", "API_ROLES", "WEB_ORIGINS"]`. On PostgreSQL, `"DATABASE_URL", "DATABASE_CA_FILE", "THREADS", "STOP_DELAY"` take the place of `"DATABASE_PATH"`, which makes 9. A variable that is not in the list is ignored without a message, so add each new setting here too.
3. Change `env:` to `key:` in front of each field, so that messages have the right name. On PostgreSQL, some of the fields are in `app/database.blood`.
4. Start `main` with `let found = boot.settings.read(NAMES)?`. Replace each `config.Loader.new().with_env_keys([...]).decode<T>()?` with `boot.settings.decode<T>(found)?`.
5. For a list of where each setting comes from, accept `settings` like `pending` and answer it before the database opens:

```blood
if args == ["settings"] {
    std.sys.Stdio.write_out(boot.settings.sources(found, NAMES))?
    return
}
```

`./server settings` then prints lines such as `PORT: settings.toml, line 1` and never a value. The app reads the files in the folder where it starts, so copy them into a container too. A name that the app does not know stops the start, because it is usually a typing mistake. So does a missing `settings.production.toml` when `APP_ENV` asks for it.
