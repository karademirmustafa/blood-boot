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

## Limits

- Only RS256, and only tokens and keys with a key ID.
- A token works until it expires, also after the user signed out at the provider. Keep their lifetime short.
- The name of the user is `sub`. Roles are read from one place in the token, which `main` names. Other claims are not passed on.
- A role that is taken away at the provider works until the token expires.
- We tested no real provider. The trial uses HTTP, a real service needs HTTPS.
