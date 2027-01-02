# Every layer in one app

A small shop with a file for each layer: [requests, responses and the mapper](app/api.blood), [an interceptor](app/client.blood), [rules](app/orders.blood), [data access with a transaction](app/store.blood) and [the wiring](app/main.blood). [Find each layer](../../docs/guide/layers.md) explains it and names the counterparts in Spring Boot.

From the repository root, with the [pinned toolchain](../toolchain/README.md):

```sh
(cd tools/trials && PATH="$PWD/../../.blood-toolchain:$PATH" blood run -- layers)
```

It tests and builds the app and fails if the guide quotes code that the app does not have.
