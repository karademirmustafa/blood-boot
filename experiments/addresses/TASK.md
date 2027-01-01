# Task: add customer addresses

The starting point is a small customer API. Every request needs `Authorization: Bearer <token>`. `API_TOKENS` maps tokens to users as `user=token,user=token`. The server also reads `PORT` and `DATABASE_PATH` (SQLite).

| Existing request | Result |
|---|---|
| `POST /customers` `{"name"}` | 201 `{"id","name"}`, owned by the caller |
| `GET /customers/{id}` | 200 `{"id","name"}` |

Add these requests:

| New request | Result |
|---|---|
| `POST /customers/{id}/addresses` `{"line","city","postal_code"}` | 201 `{"id","line","city","postal_code"}` |
| `GET /customers/{id}/addresses` | 200, a list in id order |
| `GET /customers/{id}/addresses/{address_id}` | 200, one address |
| `DELETE /customers/{id}/addresses/{address_id}` | 204 |

Rules:

1. A missing or unknown token gets 401.
2. Another user's customer gets 404, the same as a customer that does not exist. An address under the wrong customer gets 404 too.
3. Surrounding spaces are removed. An empty field, or one longer than 200 characters, gets 422 and stores nothing.
4. Addresses survive a restart.
5. A database created by the starting version keeps its customers after the upgrade.
6. Existing requests behave as before.
