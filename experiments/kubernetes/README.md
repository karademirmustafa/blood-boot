# The template on Kubernetes

Two instances of [template-postgres](../../skills/blood-boot/template-postgres) run in a cluster, and a new version replaces them while clients send requests. [app.yaml](app.yaml) and [migrate.yaml](migrate.yaml) are the files to copy. The app itself needs no change.

**Result** · All checks in [verify.py](verify.py) pass on Kubernetes 1.37 with one node, [kind](https://kind.sigs.k8s.io) 0.33:

| Case | What happened |
|---|---|
| New version under load from 16 clients | 10,210 requests, each on a new connection, were all answered. Of 10,810 on kept connections, 8 found theirs closed. |
| A version that crashes at the start | The two old pods kept serving and no request was lost |
| The database is away for 15 seconds, with one client | The first request waited 3 seconds, then 503 until it was back. The pods stayed ready and none restarted. |

Without the `preStop` wait, the same release lost 371 of 6,194 requests on new connections. That is one run. With the wait, three other runs gave the same picture.

## Release a version

1. Build the server with `BLOOD_CPU=generic blood build app.main -o server` on the kind of CPU that the cluster has, then the image with this [Dockerfile](Dockerfile). Build on a system whose glibc is not newer than that of the image, such as Ubuntu 24.04.
2. Once, create the secret `my-api` with the [settings](../../skills/blood-boot/SKILL.md#deploy) `DATABASE_URL` and `API_TOKENS`. End the address with `&connect_timeout=3`. By default a thread waits 10 seconds for a database that does not answer, and serves nobody meanwhile.
3. In both files, replace the image and the number of the version, also in the name of the Job.
4. Run the migration and wait for it. Do not go on if it fails:

   ```sh
   kubectl apply -f migrate.yaml
   kubectl wait --for=condition=complete --timeout=60s job/my-api-migrate-2
   ```

   A timeout can also mean that it still runs, so look at `kubectl logs job/my-api-migrate-2`. After a failure, fix the cause and run `kubectl delete job my-api-migrate-2` before you apply the file again. Otherwise nothing happens.

5. Replace the pods with `kubectl apply -f app.yaml && kubectl rollout status deployment/my-api`. To go back, run `kubectl rollout undo deployment/my-api`. That does not undo the migration, so the old version must [work with the new tables](../schema-change/README.md).

## Why it is set up this way

- **Wait before the stop.** Kubernetes tells the pod to stop and the nodes to send it nothing more, both at once. `preStop` lets the pod serve for 10 more seconds, until the nodes know. Then the server stops. It finishes handlers that already run, and the grace period has to cover them: 30 seconds here. It gives slow uploads and downloads only 5 more seconds, so `sleep` must be longer than the slowest of those. Raise `terminationGracePeriodSeconds` by as much.
- **Migration as a Job.** It runs once per release, before any new pod. If it fails, the old version keeps running.
- **Two different probes.** Readiness takes a pod out of service after about 6 seconds without an answer. Liveness restarts it only after about a minute, because threads that wait for the database do not answer either.

## Run it

Needs Linux, docker, kind, kubectl and Blood from [tools/install-blood.sh](../../tools/install-blood.sh). It creates a cluster and images with names of their own, deletes them again and does not change your kubectl settings. It takes about two minutes.

```sh
python3 experiments/kubernetes/verify.py .blood-toolchain/blood
```

## Limits

- A client that keeps its connection finds it closed when its pod stops, up to once per old pod. Clients and proxies usually repeat a GET then, but not a POST.
- Tested with one node and a Service. With several nodes the news of a stopping pod takes longer to arrive, and an ingress or a cloud load balancer has delays of its own. Measure it and raise the `sleep`.
- Not tested: slow uploads during a release, the loss or maintenance of a node, autoscaling, network policies and a managed cluster.
- `sleep` in `preStop` needs Kubernetes 1.30 or newer.
- [postgres.yaml](postgres.yaml) is only for the test. It has no backup, and the connection to it is not encrypted.
