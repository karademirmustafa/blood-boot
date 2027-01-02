# 2. Providers are packages of their own

Proposed on 2027-01-02. The maintainer asked for:

- the core features and their benchmarks first, and extras after that,
- providers that can be plugged in and out, so that an app takes them package by package and not all at once,
- more databases, such as MySQL, SQL Server, Oracle, MongoDB, ClickHouse, Elasticsearch and OpenSearch.

Everything below is our proposal for how to do that.

## Proposal

An app codes against one interface for each area. It installs only the provider it uses.

| Area | Interface | Providers |
|---|---|---|
| Relational data | `sql.Db` from Blood | `sql.sqlite` and `sql.pg` from Blood today. MySQL (BB-093) and SQL Server (BB-097) later. |
| Who is calling | `boot.auth.Auth` | `boot.auth.Tokens` and `boot.auth.Provider` today. They still share one package, so `Tokens` also brings `jwt`. BB-099 splits them. |
| Cache | `boot.cache.Store` | `boot.cache.Memory` in the core, and `boot.redis` as a package of its own |
| Messages, files, search | To be defined with the first provider of each | Later |

- A provider is a Blood layer for the interface. `main` names it in one place, and no handler knows which one it is.
- A provider that brings a dependency of its own is a package of its own. `boot.data` depends on `sql` and on no database.
- An interface holds only what all its providers can do. What one database does better is used through its own package, and the app then depends on that one.
- We add an interface together with its first provider, and correct it with the second one. Before that, its documentation says that it can change.
- We look for an existing Blood client first and check its license, tests, TLS and compiler version. We write our own only if none will do. This would change [decision 1](0001-independent-framework.md), which rules out a database driver of our own.
- Changing between SQLite and PostgreSQL keeps the handlers and their queries, but the column types in the migrations differ. Other databases need more: MySQL and SQL Server have no `RETURNING` as the templates use it, `sql.migrate` refuses MySQL, and `sql.Db` has no dialect for SQL Server. No change of provider moves the data.

## Evidence

- A new project that only depends on `boot.data` through Git got `boot.data`, the packages it uses (`http`, `sql`) and theirs. No other Blood Boot module and no database was among them. Git does download our repository once into the compiler's cache.
- The address app moved from SQLite to PostgreSQL without a change to its handlers and queries ([trial](../../experiments/addresses/README.md#two-instances-on-postgresql)).
- The 22 requests of the [Spring Boot comparison](../../experiments/spring-boot/README.md) and the tests of the templates can check a new relational provider, once its queries fit that database.

## Order

The core features and their measurements come first, then further providers.
