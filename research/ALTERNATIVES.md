# Existing Blood backend options

Reviewed on 2027-01-01 for [BB-003](https://github.com/karademirmustafa/blood-boot/issues/15).

**Result** · Moskito already covers most of the planned Blood Boot surface, including the first experiment in our README. Blood Boot should not start a second general framework. It should reuse upstream packages and Moskito, and add only what they lack.

## Versions

| Project | Revision | Blood pin | License | Maturity |
|---|---|---|---|---|
| [Blood](https://github.com/anomalyco/blood/tree/v0.0.30) | `v0.0.30` | n/a | MIT | Pre-alpha |
| [Moskito](https://github.com/DarthBenro008/moskito/tree/df63ca43a578967bf6e4227321d16d0eda8e6b8b) | `df63ca4` | 0.0.25 | MIT | Alpha |
| [Plasma](https://github.com/plasmaframework/plasma/tree/a6b8c4eb7923e126f92b3442f8a377e9f197198d) | `v0.1.0-alpha.6` | 0.0.28 | MIT | Developer alpha |

[Blood Web](https://github.com/anomalyco/blood-web) targets browser interfaces, so it is out of scope. We found no public repository for Aortix or Artery.

## Coverage

"Run" means we ran it. "Docs" means its documentation says so. "Planned" is on its roadmap. "No" means we found nothing.

| Planned for Blood Boot | Blood packages | Moskito | Plasma |
|---|---|---|---|
| HTTP, JSON, routing | Run | Run | Docs |
| Graceful shutdown | Run | Docs | Not checked |
| SQL and migrations | Docs (`sql`) | Run on SQLite, PostgreSQL in docs | Docs |
| New project and resource generator | `blood new` only | Run | Docs, project only |
| Typed config with value origin and redacted secrets | Docs (`config`) | Generated app uses `config` | Not checked |
| Project inspection with JSON output | `blood map`, `blood show` | Run (`explain`, `routes`) | Docs (`routes`, `doctor`) |
| API compatibility check | No | Docs (`api diff`, `review`) | No |
| Change impact analysis | No | Planned (`impact`) | No |
| OpenAPI | Docs | Docs | No |
| Login | `jwt` package | Docs, OAuth and roles planned | Docs, OAuth and OIDC without ID token verification |
| Metrics and tracing | Docs (`metrics`, `otel`) | No | No |
| Durable jobs, Redis cache | `redis` package | Planned | No |
| MCP server | `mcp` package | No | No |
| Agent token measurements | No | Published, 5 runs per cell | No |

## Our trial

We repeated the first step of our experiment, an address resource, on Linux x86-64 with Moskito and its pinned compiler:

```sh
moskito new mos && cd mos
moskito generate resource addresses customer_id:int line:string city:string
moskito check && moskito test
moskito call --fresh 'POST /addresses {"customer_id":1,"line":"A","city":"B"}' 'GET /addresses'
```

Lint found nothing, both tests passed, and the calls returned 201 and 200 with the stored address. No file was edited by hand. The application directory has 239 lines. A cold `check` took 19 s and a cold `test` 21 s. This is one run, not a benchmark, and it did not cover permissions or an existing customer API. We did not run Plasma.

Moskito [reports](https://github.com/DarthBenro008/moskito/blob/df63ca43a578967bf6e4227321d16d0eda8e6b8b/evals/README.md) 50% to 88% fewer tokens than plain Blood when building or extending an API, and no clear difference for bug fixes and reviews. Those are its own numbers from a small sample. We have not reproduced them.

## Options

| Option | Benefit | Cost |
|---|---|---|
| **A. Extend Moskito** | Starts from a working base. Effort goes into gaps: OIDC with verified tokens, metrics and tracing, impact analysis, config starters. | Depends on an alpha project that pins an older compiler. |
| B. Independent framework | Full control. | Repeats routing, generators, migrations and agent tools that already work. Must beat Moskito to be useful. |
| C. Contribute upstream only | Least code to maintain. | No Blood Boot product. Blood does not accept outside pull requests. |

We recommend A, with starters written against the official Blood packages where possible so they also work without Moskito. First check that Moskito builds with Blood 0.0.30 and ask its maintainer about planned overlap. Revisit B if either blocks us.
