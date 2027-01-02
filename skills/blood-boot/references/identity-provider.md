# Accept tokens of an identity provider

The templates read fixed tokens from `API_TOKENS`. To let users sign in with a service such as Auth0 or Keycloak, follow this [example](https://github.com/karademirmustafa/blood-boot/tree/main/experiments/identity-provider):

1. Add `tls` and the two `awslc` packages of the example to `app/package.blood`, and `std.tasks.PoolTasks` and its layers from `crypto.awslc.Sys` to `http.Client.Reactor` to `main`, each only if it is not there yet. Write `http.Client.Reactor(.{})`, which accepts only HTTPS and public addresses. In the SQLite template, also remove the grant for `["http", "tls"]` from `workspace.blood`. Run `blood pkg lock`.
2. Replace the setting `API_TOKENS` with the three `OIDC_` settings. The audience is the name of your API at the provider.
3. Create `boot.auth.Keys` once, and replace `boot.auth.Tokens(...)` with `boot.auth.Provider(...)`. Its last argument says where the token lists the roles of the user: `["realm_access", "roles"]` for Keycloak, `["roles"]` for Microsoft Entra, and the name of your own claim for Auth0. A wrong place gives nobody a role and is logged. Scopes are not roles: they say what the app asked for, not what its user may do. The guard, `boot.auth.user` and `boot.auth.Roles(...)` stay as they are, so `API_ROLES` can add roles. In `main`, replace `boot.auth.InvalidTokens` with `boot.auth.KeysUnavailable`.

Pages must send the access token for your API, not the ID token. The name of the user is the `sub` of the token, so existing rows of `API_TOKENS` users do not belong to them. Run more than one thread if you can, because one waits while the service asks for keys. Tell the user that Blood calls its `jwt` package unaudited and not for production, and let them decide.
