# The template on Kubernetes

Two instances of [template-postgres](../../skills/blood-boot/template-postgres) run in a cluster, and a new version replaces them while clients send requests. [app.yaml](app.yaml) and [migrate.yaml](migrate.yaml) are the files to copy. The app itself needs no change.

**Result** · All checks in [verify.py](verify.py) pass on Kubernetes 1.37 with one node, [kind](https://kind.sigs.k8s.io) 0.33:

| Case | What happened |
|---|---|
| New version under load from 16 clients | 10,139 requests, each on a new connection, were all answered. Of 10,772 on kept connections, 8 found theirs closed: once per client. |
| A version that does not start | The two old pods kept serving and no request was lost |
| The database restarts | 503 until it was back, then 200. No pod restarted. |

Without the `preStop` wait, the same release lost 371 of 6,194 requests on new connections. That is one run. With the wait, a second run gave the same picture.

## Release a version

1. Build the server with `BLOOD_CPU=generic blood build app.main -o server` on the kind of CPU that the cluster has, then the image with this [Dockerfile](Dockerfile). Build on a system whose glibc is not newer than that of the image, such as Ubuntu 24.04.
2. Once, create the secret `my-api` with the [settings](../../skills/blood-boot/SKILL.md#deploy) `DATABASE_URL` and `API_TOKENS`.
3. In both files, replace the image and the number of the version, also in the name of the Job.
4. Run the migration and wait for it. Stop here if it fails:

   ```sh
   kubectl apply -f migrate.yaml
   kubectl wait --for=condition=complete --timeout=60s job/my-api-migrate-2
   ```

5. Replace the pods with `kubectl apply -f app.yaml && kubectl rollout status deployment/my-api`. To go back, run `kubectl rollout undo deployment/my-api`. That does not undo the migration, so the old version must [work with the new tables](../schema-change/README.md).

## Why it is set up this way

- **Wait before the stop.** Kubernetes tells the pod to stop and the nodes to send it nothing more, both at once. `preStop` lets the pod serve for 10 more seconds, until the nodes know. If your slowest request takes more than 30 seconds, raise `terminationGracePeriodSeconds`.
- **Migration as a Job.** It runs once per release, before any new pod. If it fails, the old version keeps running.
- **Two different probes.** Readiness takes a pod out of service after about 6 seconds without an answer. Liveness restarts it only after about a minute, because threads that wait for the database do not answer either.

## Run it

Needs Linux, docker, kind, kubectl and Blood from [tools/toolchain.py](../../tools/toolchain.py). It creates a cluster of its own, deletes it again and does not change your kubectl settings. It takes about a minute and a half.

```sh
python3 experiments/kubernetes/verify.py .blood-toolchain/blood
```

## Limits

- A client that keeps its connection finds it closed once when its pod stops. Clients and proxies usually repeat a GET then, but not a POST.
- Tested with one node and a Service. With several nodes the news of a stopping pod takes longer to arrive, and an ingress or a cloud load balancer has delays of its own. Measure it and raise the `sleep`.
- Not tested: the loss of a node, autoscaling, network policies and a managed cluster.
- `sleep` in `preStop` needs Kubernetes 1.30 or newer.
- [postgres.yaml](postgres.yaml) is only for the test. It loses its data with the pod, and the connection to it is not encrypted.
