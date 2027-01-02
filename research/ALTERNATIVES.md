# Existing Blood backend options

Reviewed on 2027-01-01 for [BB-003](https://github.com/karademirmustafa/blood-boot/issues/15).

**Result** · Moskito already covers much of the planned Blood Boot surface and generated the address resource from the first experiment in our README. [One task, three ways](../experiments/addresses/README.md) tests permissions, an existing customer API and compatibility. After measuring a small prototype against Moskito, the maintainer chose to build an [independent framework](../docs/decisions/0001-independent-framework.md).

## Versions

| Project | Revision | Blood pin | License | Maturity |
|---|---|---|---|---|
| [Blood](https://github.com/anomalyco/blood/tree/v0.0.30) | `v0.0.30` | n/a | MIT | Pre-alpha |
| [Moskito](https://github.com/DarthBenro008/moskito/tree/df63ca43a578967bf6e4227321d16d0eda8e6b8b) | `df63ca4` | 0.0.25 | MIT | Alpha |
| [Plasma](https://github.com/plasmaframework/plasma/tree/a6b8c4eb7923e126f92b3442f8a377e9f197198d) | `v0.1.0-alpha.6` | 0.0.28 | MIT | Developer alpha |

[Blood Web](https://github.com/anomalyco/blood-web) targets browser interfaces, so it is out of scope. We found no public repository for Aortix or Artery.

## Coverage

This is the state before Blood Boot had modules. There is [a newer comparison](MOSKITO.md) with Moskito, from 2027-01-02.

"Run" means we ran it, with the evidence below the table. "Docs" means its documentation says so. "Planned" is on its roadmap. "No" means we found nothing.

| Planned for Blood Boot | Blood packages | Moskito | Plasma |
|---|---|---|---|
| HTTP, JSON, routing | Run | Run | Docs |
| Graceful shutdown | Run | Docs | Docs |
| SQL and migrations | Docs (`sql`) | Run on SQLite, PostgreSQL in docs | Docs |
| New project and resource generator | `blood new` only | Run | Docs, project only |
| Typed config with value origin and redacted secrets | Docs (`config`) | Generated app uses `config` | No |
| Project inspection with JSON output | `blood map`, `blood show` | Run (`explain`, `routes`) | Docs (`routes`, `doctor`) |
| HTTP API compatibility check | No | Docs (`api diff`, `review`) | No |
| Change impact analysis | Direct and indirect users of a symbol ([measured](../experiments/change-impact/README.md)) | Planned (`impact`) | No |
| OpenAPI | Docs | Docs | No |
| Login | `jwt` package | Docs, bearer guard. Sessions, OAuth and roles planned | Docs, OAuth and OIDC without ID token verification |
| Metrics and tracing | Docs (`metrics`, `otel`) | No | No |
| Durable jobs | No | In-memory jobs, durable planned | No |
| Redis | `redis` package | Planned | Docs, session storage only |
| MCP server | `mcp` package | No | No |
| Agent token measurements | No | Published, 5 runs per cell | No |

Blood HTTP and shutdown were run in [PR 58](https://github.com/karademirmustafa/blood-boot/pull/58). The Moskito runs are in the next section.

## Our trial

We repeated the first step of our experiment, an address resource, on Linux x86-64 with Moskito and its pinned compiler:

```sh
moskito new mos && cd mos
moskito generate resource addresses customer_id:int line:string city:string
moskito check && moskito test
moskito routes && moskito explain addresses.create
moskito call --fresh 'POST /addresses {"customer_id":1,"line":"A","city":"B"}' 'GET /addresses'
```

Lint found nothing, both tests passed, and the calls returned 201 and 200 with the stored address. No file was edited by hand. The application directory has 239 lines. A cold `check` took 19 s and a cold `test` 21 s. This is one run, not a benchmark, and it did not cover permissions or an existing customer API. We did not run Plasma.

Moskito [publishes](https://github.com/DarthBenro008/moskito/blob/df63ca43a578967bf6e4227321d16d0eda8e6b8b/evals/README.md) token counts against plain Blood, with five runs per cell. A new CRUD API took 88% fewer tokens. In a later round, after Moskito was changed for some of the tasks, two features on existing apps took 50% and 61% fewer, with overlapping ranges. Bug fixes and reviews showed no clear difference. We have not reproduced any of this.

## Options

| Option | Benefit | Cost |
|---|---|---|
| A. Build on Moskito as separate packages | Starts from a working base. Effort goes into gaps: OIDC with verified tokens, metrics and tracing, impact analysis, config starters. | Depends on an alpha project that pins an older compiler. |
| B. Independent framework | Full control. | Repeats routing, generators, migrations and agent tools that already work. Must beat Moskito to be useful. |
| C. Contribute upstream only | Least code to maintain. | No Blood Boot product. Blood does not accept outside pull requests. |

A was our preference. The same address task, with permissions and an existing customer API, then [ran on all three](../experiments/addresses/README.md) against one set of acceptance tests. The maintainer chose B, and [decision 1](../docs/decisions/0001-independent-framework.md) records why and what comes first. Plasma stayed a documentation-only comparison.
