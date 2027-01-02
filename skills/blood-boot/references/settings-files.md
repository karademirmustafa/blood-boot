# Settings and secrets from files

New projects from version 0.1.0 on use `boot.settings`. For others, see [below](#a-project-from-before). It reads each setting from the first of these places that has it:

1. An environment variable such as `API_TOKENS`, also an empty one. Or `API_TOKENS_FILE`, which names a file with the value. Setting both is an error.
2. `.env`, with lines such as `API_TOKENS=ada=secret`. For your own machine: a new project keeps it out of Git and out of the image.
3. `settings.production.toml` if `APP_ENV=production`, and the same for every other name. The file must exist.
4. `settings.toml`, with lines such as `PORT = 8080`.

Both TOML files belong into Git, so keep tokens and passwords out of them. The app reads all files in the folder where it starts. For a container, add `WORKDIR /app` and `COPY settings*.toml /app/` at the end of the `Dockerfile`. `HOST`, `PORT` and `DATABASE_PATH` are variables in the image, so they win there. A name in them that the app does not know stops the start, because it is usually a typing mistake. In `.env` and in variables it is ignored.

To add a setting, write a field such as `@config.Config(key: "SMTP_PASSWORD") smtp: std.Redacted<str>,` into `Settings` in `app/main.blood`, and its name into `NAMES`. `std.Redacted` never prints its value. Use it for every secret, and call `expose()` only where the value goes out.

## Secrets in production

`docker inspect` shows environment variables to everyone who may use docker. So mount a file from outside the project, where neither Git nor `docker build` finds it. The user of the image, 65532, must be able to read it:

- Docker: `-v /etc/my-api:/run/secrets:ro -e API_TOKENS_FILE=/run/secrets/tokens`, where `/etc/my-api/tokens` holds `ada=secret`. In `compose.yaml`, use `secrets`.
- Kubernetes: mount a `Secret` as a volume and set `API_TOKENS_FILE` to the path of its key.

A changed file counts after a restart. Building needs no secret, so never pass one to `docker build`.

## Show where settings come from

Accept `settings` like `pending` in `main`, and answer it before the database opens:

```blood
if args == ["settings"] {
    std.sys.Stdio.write_out(boot.settings.sources(found, NAMES))?
    return
}
```

`./server settings` then prints lines such as `PORT: settings.toml, line 1` and never a value.

## A project from before

1. Move all modules to version 0.1.0 or newer. In `app/package.blood`, copy the line of `boot.data`, name it `boot.settings` with `path: "packages/settings"` and `caps: [.Env, .Fs, .Stdio]`. Run `blood pkg lock`. Add `.env*` to `.gitignore` and `.dockerignore`.
2. In `app/main.blood`, copy `NAMES` from the template and add your own settings. Start `main` with `let found = boot.settings.read(NAMES)?`, and replace each `config.Loader.new().with_env_keys([...]).decode<T>()?` with `boot.settings.decode<T>(found)?`.
3. Change `env:` to `key:` in front of each field, so that messages have the right name. On PostgreSQL, some of the fields are in `app/database.blood`.
