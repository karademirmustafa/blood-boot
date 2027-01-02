# Tokens of an identity provider

Services such as Auth0, Keycloak or Microsoft Entra sign in users and give them signed tokens. `boot.auth.Provider` checks those tokens, so the service needs no passwords of its own. [main.blood](app/main.blood) has all of it.

> Blood calls its `jwt` package pre-alpha, unaudited and not for production. It parses the token and checks its claims. The signature is checked by [AWS-LC](https://github.com/aws/aws-lc). Decide whether that is enough for you.

## Check it

From the repository root, with the [pinned toolchain](../toolchain/README.md) and OpenSSL:

```sh
(cd tools/trials && PATH="$PWD/../../.blood-toolchain:$PATH" blood run -- identity-provider)
```

The trial plays the provider and signs tokens with OpenSSL.

| Token | Answer |
|---|---|
| Valid | 200 with the name in `sub` |
| Changed after signing, or signed with another key | 401 |
| Of another issuer, or for another audience | 401 |
| Expired more than a minute ago | 401 |
| Signed with a key that the provider has just added | 200 without a restart, in rare cases [only after 30 seconds](#keys) |
| Valid, while the provider is stopped | 200 |
| Valid, for an operation that needs a role | 200 if the token lists the role, otherwise 403 |

The log names the reason for each refused token. The module tests check the same rules and the times below with a test clock.

## Keys

- The service asks for the keys at the start and does not start without them, so that a wrong address shows at once.
- After that it asks every 10 minutes, and when a token names an unknown key, but at most every 30 seconds. So a withdrawn key stops working within about 10 minutes.
- A token gets 401 if its key is new and the service has just asked, or another thread is asking. This lasts up to 30 seconds and does not happen if the provider announces a key at least 10 minutes before it uses it.
- If the provider does not answer or sends no usable key, the known keys stay valid until it does, and the log has an error.
- The request that finds the keys too old, or names an unknown one, waits for the answer, up to 2 seconds. Looking up the host name can take longer. Its thread handles nothing else meanwhile. Anyone can cause this once in 30 seconds, so run more than one thread. A path without a route gets 404 without a look at the token.

## Cost

Checking a token takes processor time. On 2 threads with 16 connections, an operation that only returns the name answered about 32,500 requests per second, and 200,000 to 250,000 with the fixed tokens of `boot.auth.Tokens`. Asking for a role as well made no difference that we could measure (six rounds, provider: 30,972 to 33,890 without and 32,098 to 33,487 with the role). Each request checks its token twice, in `Guard` and in the operation, and `Limited` adds a third time. This was measured on one Linux machine together with the client, in three rounds of 3 seconds, without the log.

## Sign in from a browser

[browser.blood](app/browser.blood) is the same API for web pages, with `boot.login`. `/login` sends the user to the provider, and the way back starts a session. The browser gets a random cookie, and the database keeps only its hash. The [trial](../../tools/trials/browsers.blood) plays both sides:

| Step | Answer |
|---|---|
| Way back in another browser, or with a code that was used | 400 |
| Way back in the same browser | 303 to the page that the user wanted |
| Cookie after a restart of the app | 200 |
| `POST /logout` from a page of another site | 403 |
| Cookie after signing out | 401 |

[login_tests.blood](app/login_tests.blood) has the rest: an ID token that is forged or for another sign-in, links that lead to other sites, sessions that end, and a database that is away.

Each request with the cookie asks the database once. With PostgreSQL 16 and 100,000 sessions on the same machine, 4 threads and 16 connections:

| Operation | Token of `boot.auth.Tokens` | Cookie |
|---|---|---|
| Only returns the name | 125,616 per second | 34,184 |
| Reads one row | 35,735 per second | 22,479 |

Medians of four rounds of 3 seconds, with the client on the same machine and the log going nowhere. So a cookie costs about as much as reading one row.

- The code flow with PKCE, `state` and `nonce`, and only for a client with a password.
- The app does not keep the tokens of the provider, so it cannot call other services for the user.
- Signing out at the provider does not end the session here. It ends after `hours`, or with `end_all`.
- The page and the API must share an origin, and only one app with `boot.login` can use a host.
- Anyone can start at `/login` and come back with an invented code. Each time, the app asks the provider, and one thread waits up to 5 seconds. Run several threads, and limit `/login` and `/login/callback` in the proxy.
- A request with the cookie is copied once in memory, also its body.

### Passwords in the app

[own.blood](app/own.blood) does without a provider: an operation checks the name and the password, and `login.start` begins the session. [own_tests.blood](app/own_tests.blood) tries a wrong password, a user who does not exist, a page of another site, signing in again, guessing with and without a session of another user, signing out, and a database that is away: that answers 503, because 401 would send everybody to sign in again.

`hashed_password` uses Argon2id of Blood's `crypto` package with 19 MB, 2 passes and 1 lane, the smallest costs that [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) recommends. A check took 25 to 31 ms, for an unknown user as well (4 rounds of 50 on one machine). Blood calls that package unaudited.

## Limits

- Only RS256, and only tokens and keys with a key ID.
- A token works until it expires, also after the user signed out at the provider. Keep their lifetime short.
- The name of the user is `sub`. Roles are read from one place in the token, which `main` names. Other claims are not passed on.
- A role that is taken away at the provider works until the token expires.
- We tested no real provider. The trial uses HTTP, a real service needs HTTPS.
