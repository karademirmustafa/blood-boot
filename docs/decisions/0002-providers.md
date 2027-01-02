# 2. Providers are packages of their own

Accepted on 2027-01-02 by the maintainer, who asked for parts that can be plugged in and out, package by package.

## Decision

An app codes against one interface for each area. It installs only the provider it uses.

| Area | Interface | Providers |
|---|---|---|
| Relational data | `sql.Db` from Blood | `sql.sqlite` and `sql.pg` from Blood today. MySQL (BB-093) and SQL Server (BB-097) later. |
| Who is calling | `boot.auth.Auth` | `boot.auth.Tokens` and `boot.auth.Provider` today |
| Cache, messages, files, search | To be defined with the first provider of each | Later |

- A provider is a Blood layer for the interface. `main` names it in one place, and no handler knows which one it is.
- A provider that brings a dependency of its own is a package of its own. `boot.data` depends on `sql` and on no database.
- An interface holds only what all its providers can do. What one database does better is used through its own package, and the app then depends on that one.
- We add an interface together with its first provider, and correct it with the second one. Before that, its documentation says that it can change.
- We look for an existing Blood client first and check its license, tests, TLS and compiler version. We write our own only if none will do.
- Changing the provider keeps the handlers. It does not move the data, and SQL can still differ: the two templates have different column types.

## Evidence

- A new project that only depends on `boot.data` through Git got `boot.data`, the packages it uses (`http`, `sql`) and theirs. No other Blood Boot module and no database was among them. Git does download our repository once into the compiler's cache.
- The address app moved from SQLite to PostgreSQL without a change to its handlers and queries ([trial](../../experiments/addresses/README.md#two-instances-on-postgresql)).
- The 22 requests of the [Spring Boot comparison](../../experiments/spring-boot/README.md) and the tests of the templates can check a new relational provider.

## Order

The core features and their measurements come first, then version 0.1, then further providers.
