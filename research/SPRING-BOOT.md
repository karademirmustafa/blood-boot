# Features of other frameworks and Blood Boot

Reviewed on 2027-01-02. The goal is to offer what comparable frameworks offer, each part as a package that an app adds when it needs it.

**Result** · The base of a JSON API with PostgreSQL exists: routes, validation, login, migrations, metrics, scheduled work and releases under load. What is missing is split in two. The **core** is what most services need in production. We build and [measure](../experiments/spring-boot/README.md) it first. The **extras** follow as separate packages. Each row names its task in our [catalog](../tools/backlog.json), which lists the core first, then BB-115, then the extras. [Use in a company](COMPANIES.md) asks the same project other questions.

**Sources** · Spring Boot 4.2.1 ([starters](https://docs.spring.io/spring-boot/reference/using/build-systems.html), [actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)), the contents of the documentation of [Quarkus](https://quarkus.io/guides/), [Micronaut 5.1](https://docs.micronaut.io/5.1.x/core/), [Laravel 13](https://laravel.com/docs/13.x/documentation) and [Django 6.1](https://docs.djangoproject.com/en/6.1/), the [middleware](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/middleware/?view=aspnetcore-11.0) of ASP.NET Core 11, and how NestJS compares itself with [ASP.NET Core](https://docs.nestjs.com/migrating/aspnet-core) and [Laravel](https://docs.nestjs.com/migrating/laravel). "Found in" gives examples, not every framework that has the feature. [Blood Boot and Moskito](MOSKITO.md) and [existing Blood backends](ALTERNATIVES.md) cover Moskito and Plasma. [Youngblood](https://github.com/withyoungblood/youngblood) and [Bloodline](https://github.com/anything-that-has-blood/bloodline) are not reviewed yet. The list is a selection, and corrections are welcome.

## Rules for every added feature

- It is an optional package. A service that does not use it does not build it and gets no larger and no slower.
- Where several products do the same job, such as message brokers, we follow the [proposal for providers](../docs/decisions/0002-providers.md): an app adds only the package of the product it runs.
- We check Blood's own packages first and add only what is missing.
- Its pull request records requests per second, latency, memory and binary size with and without the feature. Where Spring Boot has the same feature, it is measured on the same machine.
- It works with several instances, or its documentation says that it does not.

## Available today

| Spring Boot | Blood Boot |
|---|---|
| `webmvc`, `jackson` | Typed routes and JSON from Blood's `http` package, served by `boot.web` |
| `cache` with Caffeine | `boot.cache`, one query for a missing value, a limit in bytes and seconds, hits and misses as metrics |
| `cache` with Redis, near caches (Hazelcast, Infinispan) | `boot.redis`, an optional package: Redis alone or behind the memory of each instance, which drops a value about 20 ms after a write elsewhere |
| `validation`, Bean Validation | `@rules.Rules` on the field, every wrong field in one answer, and the rules in OpenAPI |
| `jdbc`, `flyway` | Blood's `sql` package with migrations, on SQLite and PostgreSQL, and `boot.data`, which shows pending ones and answers errors |
| QueryDSL, jOOQ | `boot.query`: conditions, order and joins with typed columns beside plain SQL |
| Filters, order and pages of lists (Spring Data, Django) | `boot.query.page`, written by the resource generator |
| `security`, `security-oauth2-resource-server` | `boot.auth` with fixed tokens or an identity provider |
| Sign-in for browsers (Spring Security, Django, Laravel) | `boot.login`, at an identity provider or with passwords of your own, with sessions in the database |
| `restclient` | Blood's `http.Client` with time limits and retries, and `boot.web.Traced` |
| `devtools`, Quarkus dev mode | `boot dev` builds, migrates and restarts the app after each save. If one of the three fails, the last version answers. |
| `quartz` | `boot.jobs`, in one of several instances. Effects outside its database transaction can happen twice after a crash. |
| `micrometer-metrics`, `prometheus` endpoint | `boot.metrics` |
| `opentelemetry` | `boot.otel`, [tested](../experiments/telemetry/README.md) with the collector |
| `mappings` endpoint | `boot.describe`, as JSON and OpenAPI |
| Public routes beside protected ones (Spring Security, ASP.NET Core) | `public: true` in the declaration, with `boot.auth.GuardUnlessPublic` |
| Readiness that checks the database (`health`, ASP.NET Core), and a stop that waits for the load balancer | `boot.web.serve_checked` and `Ready`, in the PostgreSQL template |
| Caller's address behind a proxy (ASP.NET Core), and a limit without a login | `boot.auth.address` and `LimitedByAddress`, by the number of proxies. Blood 0.0.30 does not show who opened the connection. |
| Background work that survives a restart (Laravel queues, NestJS, Django tasks) | `boot.jobs.put` in the transaction that causes it, `work_next` in any instance |
| Settings from a file per environment (Spring profiles, ASP.NET Core) | `boot.settings`, below environment variables, with a list of where each one comes from |
| CORS, security headers, request log | `boot.web.Cors`, `boot.web.Secured` and `boot.web.Logged` |
| Roles (Spring Security, Django) | `boot.auth.user_with_role`, from a setting or the token of an identity provider. The generator writes tables that all read and one role changes. |
| Unchanged answers and lost updates, with `ETag` ([Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html), Django) | `boot.web.Tagged` answers 304, and `boot.web.unchanged` refuses with 412 inside the transaction that writes |
| Safe repeats of a request ([NestJS](https://docs.nestjs.com/reliability/idempotency)) | `boot.data.Once` keeps the answer for a day under the `Idempotency-Key` of the caller, in the transaction that does the work |
| Refuse work when overloaded (Quarkus, [Spring](https://docs.spring.io/spring-framework/reference/core/resilience.html)) | `serve_threads` and `serve_checked` answer 503 when more than 1,024 requests wait or one waited too long. Health checks go on. |
| Time limit per request ([ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/middleware/?view=aspnetcore-11.0)) | `serve_thread_within`, for all routes or one, also ends a wait for the database or another service |
| Limit of requests per user (Quarkus, Laravel, ASP.NET Core) | `boot.auth.Limited`, per instance |
| `test` | Blood's tests call the app without a socket, each on an empty database |
| Executable jar, AOT cache, native image | One native binary. There is no JVM to start or warm up. |

## Core, built first

"Blood has" means that Blood 0.0.30 ships a package for it. Only `http`, `sql`, `jwt`, `crypto`, `schedule`, `config`, `log`, `metrics`, `otel` and `ratelimit` are in use here already, the others are untried.

| Feature | Found in | Blood has | Task |
|---|---|---|---|
| Generator for existing resources | Laravel, Django | `boot add` writes new ones, with optional, unique and limited fields | BB-056 |
| Changes that break clients | [Moskito](MOSKITO.md) | Nothing | BB-054 |
| Requests without a running server | [Moskito](MOSKITO.md) | Tests that call the app | BB-058 |
| Fixed tokens without the package for an identity provider | Our addition | `jwt`, which both share today | BB-099 |
| Stop calling a failing service | Quarkus, NestJS, Spring Cloud | Parts only, no circuit breaker | BB-074 |
| Compressed answers | Spring Boot, ASP.NET Core | The algorithms, not for answers | BB-077 |
| File uploads | Spring Boot, Laravel, Django | No multipart parser found | BB-078 |
| Log levels at runtime | Spring Boot | `log` | BB-091 |
| Faster clean builds, checks of the setup | Developer tools, Quarkus dev mode | `watch` | BB-064, BB-065 |

[The Spring Boot comparison](../experiments/spring-boot/README.md) has the speed, memory, start and size with all finished parts on.

## Extras, as separate packages

| Feature | Found in | Blood has | Task |
|---|---|---|---|
| **Data** |  |  |  |
| Request limits shared by instances | `data-redis`, Laravel | `redis` | BB-079 |
| MySQL and MariaDB, SQL Server, Oracle | Spring Boot, Quarkus, Django in part | The SQL dialect of MySQL, no driver. Young clients by others exist, none for Oracle. | BB-093, BB-097, BB-098 |
| Elasticsearch and OpenSearch, ClickHouse, MongoDB | Starters for the first and the last | Nothing. Young clients by others exist. | BB-094 to BB-096 |
| Cassandra, Couchbase, Neo4j | Starters | Nothing | BB-123 |
| Queries without SQL, linked rows | JPA, Django, Laravel Eloquent | `sql.Table` for single tables | BB-116 |
| Test data | Laravel | Nothing | BB-117 |
| Text search | Laravel Scout, Django on PostgreSQL | Nothing for PostgreSQL | BB-118 |
| Large imports in steps | `batch-jdbc` | `csv` | BB-087 |
| Encrypted columns | Laravel | `crypto` | BB-119 |
| Audit and tenants, the first two after BB-115, and locks across instances | Micronaut, `auditevents` endpoint, NestJS | Nothing | BB-121, BB-120, BB-122 |
| Places on a map | GeoDjango | Nothing | BB-148 |
| **Protocols** |  |  |  |
| Server-sent events, WebSockets | `webmvc`, `websocket`, SignalR | `http` | BB-063, BB-068 |
| gRPC | `grpc-server`, `grpc-client` | `grpc` | BB-067 |
| XML, SOAP | `webservices` | `xml` | BB-069, BB-153 |
| GraphQL | `graphql` | Nothing | BB-090 |
| RSocket | `rsocket` | Nothing | BB-154 |
| HTTPS and HTTP/2, HTTP/3 | Spring Boot, Quarkus | `http`, `tls` (unaudited), `http.h3` | BB-086, BB-152 |
| API versions | [Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/api-version.html), [NestJS](https://docs.nestjs.com/techniques/versioning) | Nothing | BB-085 |
| Other formats, links in answers | `hateoas` | `csv`, `msgpack`, `cbor` | BB-139, BB-140 |
| Whole answers in a cache | [ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/performance/caching/output?view=aspnetcore-10.0) | `cache` | BB-138 |
| **Messages and work** |  |  |  |
| Messages between services | `kafka`, `rabbitmq`, `pulsar`, `activemq`, NestJS | `redis` only | BB-080, BB-132 to BB-134 |
| Long processes | [NestJS](https://docs.nestjs.com/reliability/workflows), Quarkus LRA | Nothing | BB-135 |
| Webhooks | [NestJS](https://docs.nestjs.com/http/webhooks) | Signatures in `mcp.events`, untested outside MCP | BB-130, BB-155 |
| Email, notifications | `mail`, Laravel | Nothing | BB-083, BB-131 |
| Object storage, images | Laravel | Signing for S3, `image` | BB-084, BB-146 |
| **Users** |  |  |  |
| Accounts, passkeys, second factor | ASP.NET Core Identity, Django, Laravel | Password hashing | BB-124, BB-125, BB-156 |
| Keys for an API | Laravel Sanctum | Nothing | BB-126 |
| LDAP, SAML | `ldap`, `security-saml2` | Nothing | BB-127, BB-128 |
| Issue tokens for other apps | `security-oauth2-authorization-server`, Laravel Passport | `jwt` | BB-129 |
| Languages | Spring, Django, Laravel | Nothing | BB-137 |
| Feature switches | Laravel Pennant | Nothing | BB-136 |
| **Development and operation** |  |  |  |
| Database started for development | [Docker Compose support](https://docs.spring.io/spring-boot/reference/features/dev-services.html), Quarkus Dev Services | Nothing | BB-082 |
| Web page of the API, recent requests | Quarkus, Laravel Telescope | Nothing | BB-141, BB-142 |
| State of a running service | `info`, `threaddump` and `heapdump` endpoints | Nothing tried | BB-143 |
| Admin page | Django | Nothing | BB-144 |
| Own commands | Laravel, Django, Micronaut | `cli.Command` | BB-145 |
| Central settings, service discovery | Micronaut, Quarkus Stork, Spring Cloud | Nothing | BB-149, BB-150 |
| AWS Lambda | Quarkus, Micronaut | Nothing | BB-151 |
| Operations as tools for AI agents, language models | Laravel | `mcp`, nothing for models | BB-089, BB-147 |

## Left out

| Feature | Reason |
|---|---|
| Dependency injection, AspectJ, auto-configuration | Blood's layers do this, and the compiler checks them |
| Reactive types, virtual threads | Blood has its own tasks and threads, so an app needs no second model |
| Events inside one process, CQRS | A function call is checked by the compiler. Work after a commit belongs to `boot.jobs`, messages to BB-080. |
| HTML templates, forms, static pages, sitemaps, feeds | Pages are a project of their own, [Veinlet](https://github.com/karademirmustafa/veinlet), so that frontend and backend are deployed apart |
| Packages for one company's service, such as Laravel Cashier for payments | The service's HTTP API and webhooks (BB-130, BB-155) cover them without code of ours to maintain |
| Rule engines and connector collections (Drools, Apache Camel) | Products of their own, which Quarkus only includes |
