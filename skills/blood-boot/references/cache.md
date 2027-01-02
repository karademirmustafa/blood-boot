# Keep results in memory

`boot.cache` is not part of the templates. Use it for what is read often and changes seldom, after you have measured that the query matters:

1. Add `boot.cache` to `app/package.blood` like `boot.data`, with the path `packages/cache` and `caps: [.Clock, .Scheduler]`, and `Dep { name: "cache", source: .Blood }`. Run `blood pkg lock`.
2. In `main`, before the settings are read, create `let memory = boot.cache.Memory.new(64_000_000, 60)?` once, for at most 64 MB and 60 seconds. Close it with `defer memory.close()` and add `cache.Error` to what `main` fails with. Put `boot.cache.Memory.Live(memory)` before `Notes.Live`. In `template-postgres`, pass `memory` to `worker` like `pool`, so that all threads share it.
3. Add `boot.cache.Store` to the `needs` of the layer and wrap the query:

   ```blood
   boot.data.found(boot.cache.cached("notes/$owner/$id", || try sql"SELECT id, text FROM notes WHERE id = $id AND owner = $owner".query_opt<Note>()))?
   ```

   The key must name everything that the result depends on. Without `$owner`, one user would see the note of another. Build keys from IDs and names of your own, not from free text of a request.
4. After every statement that changes the row, and after its transaction has ended, call `boot.cache.forget("notes/$owner/$id")`. Do it also when the statement failed, because a connection can break after the change was stored: keep the result of `try sql"..."` in a variable, forget, and only then pass it to `boot.data.found` or `stored`.
5. In tests, provide `boot.cache.Off` instead, and test one read after a write with `Memory.Live`.

Failures and missing rows are not kept. The result must be the same after it became JSON and back, which `std.Redacted` is not. The query in `cached` must not call `cached` itself. Each instance has its own memory, so after a write another instance can show the old value until its time is over. Keep that time as short as the data needs, and do not cache what a decision depends on, such as a balance or a permission. With `boot.metrics`, `memory.measured(meter.registry)?` shows `cache_hits_total` and `cache_misses_total`.

## Several instances

When another instance may not show the old value for that long, put Redis 6 or newer behind the memory. In a project from `template-postgres` that has the steps above:

1. Add `boot.redis` to `app/package.blood` like `boot.data`, with the path `providers/redis` and the same `caps`, and `Dep { name: "redis", source: .Blood, caps: [.Clock, .Fs, .Net, .Random] }`. Run `blood pkg lock`.
2. Add `@config.Config(key: "REDIS_URL") redis_url: std.Redacted<str>,` to `Settings` and `"REDIS_URL"` to the keys it is read with.
3. After the settings are read, create `let shared = boot.redis.Redis.open(settings.redis_url.expose(), "notes", 60)?` and close it with `defer shared.close()`. Add `redis.Error` to what `main` fails with. The name keeps apps apart that use the same Redis.
4. Pass `shared: boot.redis.Redis` to `worker` like `memory`, and put `boot.redis.Redis.Near(shared, memory)` in the place of `boot.cache.Memory.Live(memory)`.
5. Put `boot.redis.listening(shared, memory, || { ... })?` around `boot.web.serve_checked(...)?`.

`cached` and `forget` stay as they are. A write shows in the other instances after about 20 ms. While Redis is away, the app goes on with its memory and the database, and sends what was written meanwhile when Redis is back. If an instance stops or crashes before that, the others can show the old value until the seconds of `shared` and `memory` are over, so keep both as short as the data needs. Give Redis an eviction policy such as `allkeys-lru`. Change the name when the fields of a cached type change, because old instances run beside new ones during a release. The [README](https://github.com/karademirmustafa/blood-boot/blob/main/providers/redis/README.md) has the measurements and limits.
