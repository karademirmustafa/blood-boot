# Tokens of an identity provider

Services such as Auth0, Keycloak or Microsoft Entra sign in users and give them signed tokens. `boot.auth.Provider` checks those tokens, so the service needs no passwords of its own. [main.blood](app/main.blood) has all of it.

> Blood calls its `jwt` package pre-alpha, unaudited and not for production. It parses the token and checks its claims. The signature is checked by [AWS-LC](https://github.com/aws/aws-lc). Decide whether that is enough for you.

## Check it

From the repository root, with the [pinned toolchain](../toolchain/README.md) and OpenSSL:

```sh
python3 experiments/identity-provider/verify.py .blood-toolchain/blood
```

The script plays the provider and signs tokens with OpenSSL.

| Token | Answer |
|---|---|
| Valid | 200 with the name in `sub` |
| Changed after signing, or signed with another key | 401 |
| Of another issuer, or for another audience | 401 |
| Expired more than a minute ago | 401 |
| Signed with a key that the provider has just added | 200, without a restart |
| Valid, while the provider is stopped | 200 |

The log names the reason of each 401. The module tests check the same rules and the times below with a test clock.

## Keys

- The service asks for the keys at the start and does not start without them, so that a wrong address shows at once.
- After that it asks every 10 minutes, and when a token names an unknown key, but at most every 30 seconds. So a withdrawn key stops working within about 10 minutes.
- If the provider does not answer, the known keys stay valid until it does, and the log has an error.
- The request that finds the keys too old asks for new ones and waits up to 2 seconds. Its thread serves nobody else meanwhile.

## Cost

Checking a token takes processor time. On 2 threads with 16 connections, an operation that only returns the name answered about 32,500 requests per second, and 200,000 to 250,000 with the fixed tokens of `boot.auth.Tokens`. Each request checks its token twice, in `Guard` and in the operation. This was measured on one Linux machine together with the client, in three rounds of 3 seconds, without the log.

## Limits

- Only RS256, and only tokens and keys with a key ID.
- A token works until it expires, also after the user signed out at the provider. Keep their lifetime short.
- The name of the user is `sub`. Roles and other claims are not passed on.
- We tested no real provider. The script uses HTTP, a real service needs HTTPS.
