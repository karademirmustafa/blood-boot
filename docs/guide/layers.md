# Find each layer

This page is for people who know Spring Boot or a similar framework. It says what each part is called here and shows it in one small app, a shop that takes orders. CI tests that app and compares the code on this page with it.

Blood Boot has no annotations that act at runtime, no reflection and no container. A **service** is an interface, a **layer** is an implementation, and `main` lists the layers that the app uses. The compiler refuses an app that lacks one.

| In Spring Boot | Here | Example |
|---|---|---|
| `@RestController`, `@GetMapping` | `@derive(http.Api) service` with `@http.get`, and a layer for it | [api.blood](../../experiments/layers/app/api.blood) |
| `@RequestBody`, response classes | A `struct` with `@derive(std.Json)` | [api.blood](../../experiments/layers/app/api.blood) |
| `@PathVariable`, `@RequestParam`, `@RequestHeader` | A parameter, named in the path, `@http.query_params` or `@http.headers` | [api.blood](../../experiments/layers/app/api.blood), [tasks](../../experiments/openapi/app/main.blood) |
| `ResponseEntity` | `http.With<T>` adds headers and a status to a typed answer | [Below](#requests-and-responses) |
| MapStruct, ModelMapper | A function | [Below](#mappers) |
| `HandlerInterceptor`, `Filter` | A layer around `http.App` | [Below](#interceptors-and-headers) |
| `@ExceptionHandler`, `ProblemDetail` | Failures in the signature, each with a status | [Below](#errors) |
| Bean Validation | `@rules.Rules` on the field and `boot.data.checked`, every wrong field in one answer | [api.blood](../../experiments/layers/app/api.blood) |
| `@Service` | A `service` and its layer | [orders.blood](../../experiments/layers/app/orders.blood) |
| `@Repository`, `JdbcClient` | A `service` whose layer needs `sql.Db` | [store.blood](../../experiments/layers/app/store.blood) |
| QueryDSL, jOOQ | `boot.query` | [Queries](../../experiments/queries/README.md) |
| `@Transactional` | `sql.tx_write`, only for the statements sent through it | [Below](#data-and-transactions) |
| Flyway | A list of `sql.Migration` and `boot.data.migrate` | [store.blood](../../experiments/layers/app/store.blood) |
| `@Autowired`, `@Configuration`, `@Bean` | `needs` and `provide` | [Below](#putting-it-together) |
| `@ConfigurationProperties` | A `struct` with `@derive(config.Config)` | [main.blood](../../experiments/layers/app/main.blood) |
| Spring Security, `formLogin` and `PasswordEncoder` | `boot.login.Login.own` with `hashed_password` and `right_password` | [Passwords in the app](../../experiments/identity-provider/README.md#passwords-in-the-app) |
| Spring Security, `oauth2Login` and sessions | `boot.login.Browser` and `Callback` with `boot.login.Users` | [Sign in from a browser](../../experiments/identity-provider/README.md#sign-in-from-a-browser) |
| Spring Security, tokens | `boot.auth.Guard` with `Tokens` or `Provider` | [Identity provider](../../experiments/identity-provider/README.md) |
| `permitAll()` for a path | `public: true` in the declaration, with `boot.auth.GuardUnlessPublic` | [Skill](../../skills/blood-boot/references/access.md#open-an-operation-to-everyone) |
| Roles, `@PreAuthorize`, `@Secured` | `boot.auth.user_with_role` | [Below](#roles) |
| `RestClient`, `@HttpExchange` | `http.Client`, or the client that `@derive(http.Api)` writes | [Service call](../../experiments/service-call/README.md) |
| `@Scheduled`, Quartz | `boot.jobs`, on PostgreSQL | [Scheduled jobs](../../experiments/scheduled-jobs/README.md) |
| `@Async`, Spring Modulith events, a queue | `boot.jobs.put` and `work_next`, on PostgreSQL | [Queue](../../experiments/scheduled-jobs/README.md#work-that-waits-in-a-queue) |
| Tracing with Micrometer | `boot.web.Logged` and `Traced`. They continue a `traceparent` and write to the log. | [Service call](../../experiments/service-call/README.md) |
| Actuator `health` and `prometheus` | `boot.web.Health` and `Ready`, `boot.metrics` | [Modules](../../packages/README.md) |
| OpenTelemetry export (OTLP) | `boot.otel` | [Telemetry](../../experiments/telemetry/README.md) |
| `@MockitoBean` | Another layer for the same service | [Below](#tests-without-a-database) |
| `@Cacheable`, `@CacheEvict`, Caffeine | `boot.cache.cached` and `boot.cache.forget` | [Below](#caching) |

Small resources do not need every layer. The [generator](first-api.md#3-add-a-resource) keeps routes, rules and SQL of a resource in one file. Split a resource as shown here when it gets rules of its own.

## Requests and responses

A return type such as `Order.View` becomes JSON with the status of the route. With `http.With<Order.View>` the answer also carries headers, and API descriptions still show its type:

```blood
        http.With.created(Order.View.of(move order)).with_header("Location", location)
```

Use `http.Response` for anything else. It carries every kind of body, but has no type to describe.

## Mappers

What callers see is a type of its own, so a new column does not appear in the API by accident:

```blood
/// The mapper. A new field in `Order` stays private until someone adds it here.
fn Order.View.of(move order: Order) -> Order.View {
```

If `Order.View` gets a field that the mapper does not fill, the app does not compile.

## Interceptors and headers

An interceptor is a layer that needs the app and is an app. This one checks a header of each request and adds one to each answer:

```blood
layer NeedsClient: http.App needs { http.App } fails { http.RouteConflict } {
    fn routes(mut b: http.RouterBuilder) fails { http.RouteConflict } { http.App.routes(mut b)? }

    fn handle(mut req: http.Request) -> http.Response {
        let answer = match req.header("X-Client") {
            .Some(_) => http.App.handle(mut req),
            .None => http.problem(400u16, "X-Client is missing"),
        }
        answer.with_header("X-Api-Version", "1")
    }
}
```

`boot.auth.Guard`, `boot.web.Cors`, `boot.web.Secured` and `boot.web.Logged` are built the same way.

## Roles

`boot.auth.Guard` lets only known users in. An operation that only some of them may use names the role, and every other user gets 403:

```blood
        let _ = boot.auth.user_with_role(auth, "keeper")?
```

Here `API_ROLES=bob=keeper` gives the role. With an identity provider, it can come from the token. For a table that everyone reads and only one role changes, the [generator](../../skills/blood-boot/SKILL.md#add-a-resource) writes the whole resource.

## Errors

A function lists its failures after `fails`. The compiler refuses a caller that neither handles nor lists one of them, so no declared failure is forgotten. A bug such as an index out of range is not a failure and still stops the process. `std.NotFound` answers 404, `boot.auth.Denied` 401 and `boot.auth.Forbidden` 403. An error of your own either gets a status with `impl http.Status`, or the API turns it into an answer:

```blood
            OutOfStock { left } => fail http.Answered { answer: http.problem(409u16, "only $left left") },
```

The caller gets `{"title":"Conflict","status":409,"detail":"only 1 left"}`, in the format of [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457).

## Data and transactions

All statements sent through `tx` happen or none of them. Returning commits, and any failure undoes them:

```blood
    sql.tx_write(|mut tx: sql.Tx| -> Option<Order> {
        if tx.exec(sql"UPDATE products SET stock = stock - $count WHERE name = $product AND stock >= $count")? == 0 { return .None }
```

Unlike `@Transactional`, this does not reach into other functions. A query without `tx`, or a call of a function that needs `sql.Db`, is not part of the transaction, and its changes stay after a failure. To include such calls, wrap them in `provide { sql.InTx(tx.id()) } { ... }`.

`$count` is sent as a parameter and never becomes part of the SQL.

## Caching

`cached` returns the value of a key, or runs the query and keeps its result. Threads that ask for the same missing value wait for one query. Only if it fails or finds nothing does each ask again:

```blood
        boot.data.stored(boot.cache.cached(product_key(name), || try sql"SELECT name, cents, stock FROM products WHERE name = $name".query_opt<Product>()))?
```

Each write forgets the key, also when it seems to have failed, because a connection can break after the change was stored. If you leave this out, callers see the old value until its time is over:

```blood
        boot.cache.forget(product_key(product))
```

Name everything in the key that the result depends on. For data of one user, that includes the user.

With several instances, each has a memory of its own, and a write in one of them shows in the others only when the time is over. The optional [`boot.redis`](../../providers/redis/README.md) changes that. Only the layer in `main` is another one, and the calls above stay the same.

## Putting it together

`main` lists the layers. Each one uses those to its left:

```blood
        provide { std.Log.Null, log.Stderr(.{}), sql.sqlite.Open("shop.db", .{}), boot.auth.Tokens(settings.tokens.clone()), boot.auth.Roles(boot.auth.roles(settings.roles)?), boot.cache.Memory.Live(memory), Store.Sql, Orders.Live, Api.Live, Api.Http.App, NeedsClient, boot.auth.Guard, boot.web.Logged } {
```

A request therefore goes from right to left. It is logged first, then its token is checked, then the header. Move `NeedsClient` to the right of `boot.auth.Guard` to check the header before the token. The [templates](../../skills/blood-boot/SKILL.md#start-a-project) also log failed SQL, answer health checks and can allow web pages of other origins.

## Tests without a database

A test lists other layers. `Store.Empty` is a shop with nothing left:

```blood
    provide { Store.Empty, Orders.Live } {
        assert try { let _ = Orders.place("ada", "tea", 1)?; false } catch { OutOfStock { left } => left == 0, error => fail error }
```

The [other tests](../../experiments/layers/app/app_tests.blood) send requests through every layer, with a database in memory.
