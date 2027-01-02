# Sign in users of a web page

A program sends a bearer token. A web page should not keep one, because every script on the page could read it. `boot.login` signs its users in at the provider, or [by a password in the app](#sign-in-users-with-a-password), and gives the browser a cookie that scripts cannot read. Handlers stay as they are. The [example](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/identity-provider/app/browser.blood) has all of it:

1. Add `boot.login` to `app/package.blood` like `boot.auth`, with the path `packages/login`, and the client and `tls` packages of step 1 in [identity-provider.md](identity-provider.md). Run `blood pkg lock`.
2. Append a migration with `up: boot.login.TABLE`.
3. Create `boot.login.Login.load(...)` once at the start and close it at the end. `address` is where browsers find the app. At the provider, allow `<address>/login/callback` as the address to return to, and `<address>/` after signing out.
4. Put `boot.login.Users(login)` after the layer that knows the tokens, and `boot.login.Browser(login), boot.login.Callback(login)` right after the guard, inside `Cors`, `Secured` and `Logged`. Both need the database. Put `boot.auth.Roles(...)` after `Users` if `API_ROLES` should count for these users too. `LimitedByAddress` stays between the guard and `Browser`, so that it knows who is signed in. It does not see `/login` and `/login/callback`, where each call can make the app ask the provider, so limit those two in the proxy and run several threads.
5. Let the provider put the roles into the ID token. Keycloak needs "Add to ID token" in the mapper of the roles for that. Otherwise users have no role, and the log says so at each sign-in.

The page sends its user to `/login?to=/tasks`. If an answer is 401, the session is over: go there again. To sign out, submit `<form method="post" action="/logout">`. `boot.login.end_all(name)` signs a user out everywhere, such as after a role was taken away. Until then, the roles are those of the last sign-in, at most `hours` old.

The page and the API must share an origin, so let the web server pass the API's paths on. If it passes on `/api/login` as `/login`, `address` ends with `/api`. With `Cors`, name that origin in `WEB_ORIGINS`. A request with the cookie that changes something must come from a page of that origin, otherwise it gets 403. So does one without a token from a page of another origin, also for an operation that is open to everyone. A `GET` is not checked, so it must not change data. Only one app with `boot.login` can use a host, because the cookies have fixed names. A user of `API_TOKENS` with the same name as a `sub` of the provider is the same user for the app.

## Sign in users with a password

Without a provider, the app keeps the passwords. This [example](https://github.com/karademirmustafa/blood-boot/blob/main/experiments/identity-provider/app/own.blood) has the operation for it:

1. Do steps 1, 2 and 4 above, without the client, `tls` and `Callback`. Create `boot.login.Login.own(address)` once at the start and close it at the end.
2. Store `boot.login.hashed_password(password)?` for a user, never the password. Take passwords as `std.Redacted<str>`, so that no log shows them.
3. Write an operation with `public: true` and `body_plan: .Worker` that checks `boot.login.right_password(password, stored)?`, also with `.None` for a user who does not exist, and fails with `boot.auth.Denied.Unknown` if it is wrong. Otherwise it answers with `login.start(name, roles, cookies)?` as the header `Set-Cookie`.
4. Limit the tries, or somebody can guess passwords without an end. Put `boot.auth.LimitedPath("/session", addresses, proxies)` outside `Browser`, which counts per address and also those who are signed in, and call `tries.count(name)?` first in the operation. Both are `boot.auth.Limits`, such as `new(10, 10)` and `new(60, 60)`: with a stricter limit per address, one caller alone cannot lock out a user. If `proxies` is wrong, all callers share the limit per address. Each check takes about 20 MB of memory and 25 to 30 ms of processor time.

The rest is as above: `Browser` answers `POST /logout`, `end_all(name)` ends all sessions, such as after a new password, and while the database is away a request with a cookie gets 503, not 401, so nobody is sent to sign in again. A user who signs in again keeps the old session unless the operation passes on the header `Cookie`, as in the example. Registering, confirming an address and a forgotten password are yours to write.
