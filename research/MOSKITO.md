# Blood Boot and Moskito, feature by feature

Reviewed on 2027-01-02. [Moskito](https://github.com/DarthBenro008/moskito/tree/df63ca43a578967bf6e4227321d16d0eda8e6b8b) at `df63ca4`, its newest commit that day, from its documentation, parts of its code and our [earlier trial](ALTERNATIVES.md#our-trial). Blood Boot at `main`. "Tested" means that our CI runs a test for it. "Not found" means that we found nothing in Moskito's documentation and code. The list is a selection, and corrections are welcome.

**Result** · Moskito is ahead in daily work: its generator, its `dev` server, its migration tools and its checks for breaking changes. Blood Boot is ahead in what several instances need: sign-in with an identity provider, metrics, scheduled work and releases tested under load. The rows with a BB number are tasks in our [catalog](../tools/backlog.json).

| | Blood Boot | Moskito |
|---|---|---|
| **Write an API** | | |
| Resource with table, routes and test from one command | Yes, each row belongs to its caller | Yes, without owners |
| Links between resources | Yes | Yes, and a route that returns the linked row |
| Lists | 100 rows, next page, filter by the first link | 100 rows, next page, filter by most fields |
| Optional, unique and limited fields in the generator | Yes | Yes |
| Add a field to an existing resource | No, BB-056 | Yes |
| Every wrong field named in one answer | Yes | Not found |
| **Check a change** | | |
| Routes, types and errors as JSON | Yes | Yes, with source lines, effects and tests |
| OpenAPI 3.1 | Yes, checked with a validator and a generated client | Yes |
| Find changes that break clients | No, BB-054 | Yes, and a review of a patch |
| What a change of the code affects | With the compiler's `blood show --callers --all`, for [most definitions](../experiments/change-impact/README.md) | `impact` planned |
| Try requests on an empty or copied database | No, BB-058 | Yes, with SQLite |
| Build, migrate and restart on save | Yes, `boot dev` | Yes |
| Check the toolchain, settings, database and port, and suggest fixes | No, BB-065 | Yes, `doctor` |
| JSON output of the tools | Of the compiler and `boot.describe` | Of every command except `dev` |
| Try the generator without writing files | No | Yes, `--dry-run` |
| **Data** | | |
| SQLite and PostgreSQL | Yes | Yes |
| Show pending migrations and their risk first | Yes, with a warning. Nobody has to approve it. | Yes, and destructive ones need approval |
| Stop the start while migrations are pending | Yes | Yes |
| Several instances migrate at once | Tested, the others [wait](../packages/README.md) | Yes, the others wait |
| A failed migration leaves nothing behind | Tested, also with a [killed process](../experiments/postgres/README.md) | Yes |
| Find manual changes to the schema | No | Yes, `db diff` |
| Database for tests | An empty schema per test, with the migrations | A transaction per test that is rolled back, and generated rows |
| [Required column without downtime](../experiments/schema-change/README.md) | Tested | Not found |
| Encrypted PostgreSQL connections, connection pooler | Tested | Not found |
| **Secure** | | |
| Every route needs a token | Yes, in every new project. Single routes can be public. | Once `Guard` is added. Single routes can be public. |
| Tokens of an identity provider (OIDC, RS256) | Yes | Planned (OAuth) |
| Limit of requests per user | Yes, per instance | Planned |
| Roles | Yes, from a setting or the token of an identity provider | Planned. An example checks an admin flag by hand. |
| CORS, request IDs, request log | Yes | Yes |
| Security headers | Yes | Yes |
| **Run it** | | |
| Several threads, clean stop | Yes | Yes |
| Refuse requests with 503 when too many wait | Yes, by number and by time | Yes |
| Several instances, [releases under load](../experiments/kubernetes/README.md), Kubernetes | Tested | Not found |
| Metrics for Prometheus | Yes | Not found |
| Traces, logs and metrics over OTLP | Yes, [tested](../experiments/telemetry/README.md) with an OpenTelemetry collector | Not found |
| Calls to other services with time limits, retries and one trace | Yes, [tested](../experiments/service-call/README.md) | Not found |
| Scheduled work that runs once across instances | Yes | Planned |
| Background work | `boot.jobs`, in PostgreSQL | In memory, lost at a restart |
| Streams and server-sent events | Not tried, BB-063 | Yes |
| Systems | Linux x86-64, Linux arm64 and macOS, tested | Linux x86-64 and macOS, tested in its CI. Windows compiles. |
| Cloudflare Workers | No, not planned | Yes, with SQLite |
| **With agents** | | |
| Instructions for agents | Installable skill, whose templates and generator CI runs | `AGENTS.md` in every project |
| Measured saving of tokens | No, [issue 52](https://github.com/karademirmustafa/blood-boot/issues/52) | [Published](https://github.com/DarthBenro008/moskito/blob/df63ca43a578967bf6e4227321d16d0eda8e6b8b/evals/README.md), five runs per task |
| Blood version | 0.0.30 | 0.0.25 |

Both are young: neither is ready for production, and Blood calls its TLS and cryptography unaudited.

Speed, from our [comparison](../experiments/addresses/README.md) on 2027-01-02: with default settings, Blood Boot serves 2.6 times the reads and 2.3 times the writes of Moskito. Moskito's default uses 16 worker threads so that a slow handler delays nobody, and Blood Boot's does not. Without them, Moskito is ahead by 26% on reads and 5% on writes. Without request logs, cheaper queries in the older Blood release it uses account for most of its lead on reads.
