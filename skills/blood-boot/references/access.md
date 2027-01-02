# Who may do what

## Allow something only to some users

For a table that all users share, such as categories, `boot add` with `--writers admin` writes all of this, see [Add a resource](../SKILL.md#add-a-resource). By hand:

1. In the operation, call `boot.auth.user_with_role(auth, "admin")?` instead of `boot.auth.user(auth)?`, and add `boot.auth.Forbidden` to its `fails`. A known user without the role gets 403.
2. Start the app with `API_ROLES=ada=admin,bob=editor`. A user can appear several times. A project from before the templates had `API_ROLES` needs three changes in `main`: the setting `@config.Config(env: "API_ROLES") roles: str = "",` with its name in `with_env_keys`, `boot.auth.Roles(boot.auth.roles(settings.roles)?)` right after `boot.auth.Tokens(...)`, and `boot.auth.InvalidRoles` among the errors.
3. Test both: in the test, put `boot.auth.Roles([("ada", "admin")])` after `boot.auth.Tokens(...)`.

An identity provider can send the roles in its [token](identity-provider.md) instead. A change of `API_ROLES` needs a restart.

## Open an operation to everyone

Every operation needs a token unless its declaration says `public: true`:

```blood
    @http.get(path: "/", public: true, body_plan: .Worker)
```

1. Remove `boot.auth.user(auth)?` from the operation in the layer, because it refuses a caller without a token.
2. Change the test: the generated one expects 401 without a token.
3. Do not open an operation whose SQL filters by `owner`, since nobody is the owner then. `boot.auth.Limited` does not count requests without a token, but `boot.auth.LimitedByAddress` does.

This works with `boot.auth.GuardUnlessPublic(Api.Http.contract())` in `main` and in the tests, as in the templates. With `boot.auth.Guard`, every operation stays closed. `boot.describe` shows which ones are public.
