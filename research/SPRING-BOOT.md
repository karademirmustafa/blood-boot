# Spring Boot features and Blood Boot

Reviewed on 2027-01-02. We read the [starters](https://docs.spring.io/spring-boot/reference/using/build-systems.html) and [actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) of Spring Boot 4.2.1, the titles of the [Quarkus guides](https://quarkus.io/guides/) and the chapters of the [Micronaut 5.1 documentation](https://docs.micronaut.io/5.1.x/core/). Blood Boot at `main`, Blood at 0.0.30. The list is a selection, and corrections are welcome.

**Result** · The core of a JSON API with PostgreSQL exists: routes, validation, login, migrations, metrics, scheduled work and releases under load. The largest gaps are caching, readiness, protection against overload, trace export, files, messaging and sign-in for browsers. Each gap below is a task in our [catalog](../tools/backlog.json).

[The same API in Spring Boot](../experiments/spring-boot/README.md) compares speed, memory, start and builds. [Blood Boot and Moskito](MOSKITO.md) compares the features inside the Blood ecosystem.

## Rules for every added feature

- It is an optional module. A service that does not use it gets no larger and no slower.
- We check Blood's own packages first and add only what is missing.
- Its pull request records requests per second, latency, memory and binary size with and without the feature. Where Spring Boot has the same feature, it is measured on the same machine.
- It works with several instances, or its documentation says that it does not.

## Available today

| Spring Boot | Blood Boot |
|---|---|
| `webmvc`, `jackson` | Typed routes and JSON from Blood's `http` package, served by `boot.web` |
| `validation` | `boot.data.Problems`, every wrong field in one answer |
| `jdbc`, `flyway` | Blood's `sql` package with migrations, on SQLite and PostgreSQL, and `boot.data` for errors |
| `security`, `security-oauth2-resource-server` | `boot.auth` with fixed tokens or an identity provider |
| `restclient` | Blood's `http.Client` with time limits and retries, and `boot.web.Traced` |
| `quartz` | `boot.jobs`, in one of several instances. Effects outside its database transaction can happen twice after a crash. |
| `micrometer-metrics`, `prometheus` endpoint | `boot.metrics` |
| `mappings` endpoint | `boot.describe`, as JSON and OpenAPI |
| `test` | Blood's tests call the app without a socket, each on an empty database |
| Executable jar, AOT cache, native image | One native binary. There is no JVM to start or warm up. |

## Gaps, most useful first

"Blood has" means that the pinned release ships a package for it. Only `http`, `jwt`, `schedule`, `config` and `log` are in use here already, the others are untried.

| Feature | Found in | Blood has | Task |
|---|---|---|---|
| Roles | `security` | `jwt` | BB-060 |
| Security headers | `security` | Nothing | BB-061 |
| Durable background work | `rabbitmq`, `jms`, `kafka` with a broker | `schedule` for retries | BB-062 |
| Rebuild on save, checks of the setup | Developer tools, Quarkus dev mode | `watch` | BB-057, BB-065 |
| Public routes beside protected ones | `security` | A mark in the route description (`is_public`). We did not find how to set it. | BB-070 |
| Readiness that checks the database | `health` endpoint | Nothing | BB-071 |
| Cached results | `cache` | `cache` | BB-072 |
| Refuse work when overloaded | Quarkus load shedding, `@ConcurrencyLimit` in [Spring](https://docs.spring.io/spring-framework/reference/core/resilience.html) | `http.OffloadGate`, which limits work in flight, and an overload answer | BB-073 |
| Stop calling a failing service | Quarkus fault tolerance, Spring Cloud | Parts only, no circuit breaker | BB-074 |
| Export traces | `opentelemetry`, `zipkin` | `otel` | BB-075 |
| Unchanged answers and lost updates (`ETag`) | [Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html) | `http.check_conditions`. Its use from an `http.App` is unproven. | BB-076 |
| Compressed answers | Setting of the web server | The algorithms, not for answers | BB-077 |
| File uploads | `webmvc` | No multipart parser found | BB-078 |
| State shared by instances | `data-redis` | `redis` | BB-079, BB-092 |
| Messages between services | `kafka`, `rabbitmq`, `pulsar` | `redis`. No Kafka or AMQP client. | BB-080 |
| Sign-in for browsers | `security-oauth2-client`, `session-jdbc`, `session-data-redis` | Cookies and password hashing | BB-081 |
| gRPC | `grpc-server`, `grpc-client` | `grpc` | BB-067 |
| Server-sent events | `webmvc` | `http` | BB-063 |
| WebSockets | `websocket` | `http` | BB-068 |
| XML | `webservices` for SOAP | `xml` | BB-069 |
| Database started for development | [Docker Compose support](https://docs.spring.io/spring-boot/reference/features/dev-services.html), Quarkus Dev Services | Nothing | BB-082 |
| Email | `mail` | Nothing | BB-083 |
| Object storage | No starter | Signing for S3 | BB-084 |
| API versions | [Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/api-version.html) | Nothing | BB-085 |
| HTTPS and HTTP/2 without a proxy | Setting of the web server | `http`, `tls` (unaudited) | BB-086 |
| Large imports in steps | `batch-jdbc` | `csv` | BB-087 |
| Settings from files, log levels at runtime | Core, `loggers` endpoint | `config`, `log` | BB-088, BB-091 |
| Operations as tools for AI agents | Our addition | `mcp` | BB-089 |
| GraphQL | `graphql` | Nothing | BB-090 |

## Not planned

| Feature | Reason |
|---|---|
| Dependency injection, AspectJ, auto-configuration | Blood's layers do this, and the compiler checks them |
| JPA and Hibernate | SQL stays visible in the code |
| Thymeleaf and other templates | Pages belong to a separate frontend such as [Veinlet](https://github.com/karademirmustafa/veinlet) |
| LDAP, SAML, own authorization server | An identity provider can offer these and give the service a token |
| Service discovery, configuration server | Kubernetes and its settings cover this |
| MongoDB, Cassandra, Couchbase, Neo4j, Elasticsearch | Blood has no clients. A concrete request would change this. |
| JMS, RSocket, SOAP | Little use in new services. A concrete request would change this. |
