# Blood Boot and Moskito, feature by feature

Reviewed on 2027-01-02. [Moskito](https://github.com/DarthBenro008/moskito/tree/df63ca43a578967bf6e4227321d16d0eda8e6b8b) at `df63ca4`, its newest commit that day, from its documentation and our [earlier trial](ALTERNATIVES.md#our-trial). Blood Boot at `main`, where each "Yes" has a test that CI runs. Moskito may have more than its documentation says: corrections are welcome.

**Result** · Moskito is ahead in daily work on one machine: its generator, its `dev` server and its checks for breaking changes. Blood Boot is ahead in running an API in production: several instances, sign-in with an identity provider, metrics, scheduled work and releases without lost requests. The gaps we want to close are in the [task catalog](../tools/backlog.json).

| | Blood Boot | Moskito |
|---|---|---|
| **Write an API** | | |
| Resource with table, routes and test from one command | Yes, each row belongs to its caller | Yes, without owners |
| Links between resources | Yes | Yes, and a route that returns the linked row |
| Lists | 100 rows, next page, filter by the first link | 100 rows, next page, filter by most fields |
| Optional, unique and limited fields in the generator | No, BB-055 | Yes |
| Add a field to an existing resource | No, BB-056 | Yes |
| Every wrong field named in one answer | Yes | Not found |
| **Check a change** | | |
| Routes, types and errors as JSON | Yes | Yes, with source lines, effects and tests |
| OpenAPI 3.1 | Yes, checked with a validator and a generated client | Yes |
| Find changes that break clients | No, BB-054 | Yes, and a review of a patch |
| Everything that a change of the code affects | Yes, [measured](../experiments/change-impact/README.md) with the compiler | Planned |
| Try requests on an empty or copied database | No, BB-058 | Yes |
| Build, migrate and restart on save | No, BB-057 | Yes |
| **Data** | | |
| SQLite and PostgreSQL | Yes | Yes |
| Show pending migrations and their risk first | No, BB-059 | Yes, and destructive ones need approval |
| Stop the start while migrations are pending | No, BB-059 | Yes |
| [Interrupted and parallel migrations](../experiments/postgres/README.md), [required column without downtime](../experiments/schema-change/README.md) | Tested | Not found |
| Encrypted PostgreSQL connections, connection pooler | Tested | Not found |
| **Secure** | | |
| Every route needs a token unless it is public | Yes, except `/healthz` | Yes, and single routes can be public |
| Tokens of an identity provider (OIDC, RS256) | Yes | Planned (OAuth) |
| Limit of requests per user | Yes, per instance | Planned |
| Roles | No, BB-060 | Planned. An example checks an admin flag by hand. |
| CORS, request IDs, request log | Yes | Yes |
| Security headers | No, BB-061 | Yes |
| **Run it** | | |
| Several threads, clean stop | Yes | Yes |
| Several instances, [releases under load](../experiments/kubernetes/README.md), Kubernetes | Tested | Not found |
| Metrics for Prometheus | Yes | Not found |
| Calls to other services with time limits, retries and one trace | Yes, [tested](../experiments/service-call/README.md) | Not found |
| Scheduled work that runs once across instances | Yes | Planned |
| Background work | No, BB-062 | In memory, lost at a restart |
| Streams and server-sent events | Not tried, BB-063 | Yes |
| Linux x86-64, Linux arm64, macOS | Tested in CI | Linux and macOS, Windows compiles |
| Cloudflare Workers | No, not planned | Yes, with SQLite |
| **With agents** | | |
| Instructions for agents | Installable skill, whose templates and generator CI runs | `AGENTS.md` in every project |
| Measured saving of tokens | No, [issue 52](https://github.com/karademirmustafa/blood-boot/issues/52) | [Published](https://github.com/DarthBenro008/moskito/blob/df63ca43a578967bf6e4227321d16d0eda8e6b8b/evals/README.md), five runs per task |
| Blood version | 0.0.30 | 0.0.25 |

Both are young: neither is ready for production, and Blood calls its TLS and cryptography unaudited.

Speed is a separate question. In our [only comparison](../experiments/addresses/README.md), from 2027-01-01, tuned Moskito was faster on reads. [Issue 37](https://github.com/karademirmustafa/blood-boot/issues/37) tracks the gap.
