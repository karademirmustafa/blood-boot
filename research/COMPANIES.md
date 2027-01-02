# Use in a company

Reviewed on 2027-01-02. The [feature list](SPRING-BOOT.md) compares functions. This page asks what a company checks before it depends on a framework.

**Result** · Not yet for a service that a business depends on. Running several instances, releases under load and monitoring are tested. What is missing is mostly proof and promises around the code: where a release comes from, what a version guarantees, and how to restore a service.

## What exists and what is missing

| Question | Today | Missing | Task |
|---|---|---|---|
| Do our users sign in with our identity provider? | `boot.auth.Provider` checks RS256 tokens and reads roles. [Tested](../experiments/identity-provider/README.md) against a script, not a real provider. `boot.login` signs visitors of a web page in, with a password or through a provider. | A trial with Keycloak | BB-184 |
| Who changed what? | A log line per request, without the user | An audit entry saved with the change | BB-121 |
| Can one customer see the data of another? | The generator filters by user | Tenants that a query cannot forget | BB-120 |
| Where do secrets live? | Environment variables or files, hidden from output by `std.Redacted` | A central store, renewal without a restart | BB-149 |
| Is this archive the one you built? | SHA-256 sums beside the archives, tags that cannot move, pinned actions, and from the next release on a signed record of the build | | |
| What is inside? | License texts in each archive, and `boot bom`, which lists the packages of a project as CycloneDX | Licenses of the linked C code in that list | |
| What happens with a vulnerability? | [Private reports](../SECURITY.md), an advisory with the fix, no promised time | A check of dependencies | BB-185 |
| Can we move to the next version? | [A promise](../docs/VERSIONS.md) from 0.1.0 on, and [steps](../CHANGELOG.md) that CI follows in a project of the last release | | |
| Do our API changes break clients? | An OpenAPI document | A comparison of two versions | BB-054 |
| Can we run it? | Containers, [Kubernetes](../experiments/kubernetes/README.md), a [table change](../experiments/schema-change/README.md) without an outage, metrics and traces | Backup and restore, replacing keys, one guide for all of it | BB-183 |
| Does it last? | Load tests of seconds | A day under load | BB-186 |
| Can we export and erase personal data? | Nothing | Both for one person | BB-187 |

The tasks above come after 0.1.0, apart from BB-054. Audit and tenants are the first two features then.

## What speaks against it

No task here removes these, so decide with them in mind:

- **The language is young.** Blood calls itself pre-alpha and changes often. Blood 2027.1.1 will change `main` and every layer of an app.
- **One maintainer.** Nobody else can release a fix.
- **A bug ends the process.** An index out of range stops the whole server, not only its request. The platform has to restart it.
- **Cryptography is not audited.** Blood says so about its TLS and JWT packages. AWS-LC checks the signatures. Put a proxy with TLS in front.
- **Nobody is known to run it in production.**
