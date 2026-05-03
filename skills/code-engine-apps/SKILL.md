---
name: code-engine-apps
description: Use this skill when the user wants to create, deploy, update, scale, configure, or troubleshoot IBM Cloud Code Engine applications. Triggers on: 'deploy app', 'create application', 'CE app', 'Code Engine application', 'scale to zero', 'min instances', 'rolling update', 'registry secret', 'private image', 'revision', 'traffic split', 'application logs', 'app not starting', 'cold start'.
---

# Code Engine Applications

## Prerequisites for every session

CE project context is **not sticky across logins**. Always run both steps before
any CE command:

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

Verify you are in the right project before making changes:

```bash
ibmcloud ce project current
```

---

## Creating an application

### Basic public-image deploy

```bash
ibmcloud ce application create \
  --name my-app \
  --image icr.io/my-namespace/my-image:latest \
  --port 8080 \
  --cpu 0.25 \
  --memory 0.5G \
  --min-scale 0 \
  --max-scale 10
```

`application create` **blocks by default** until the app reaches Ready. If you
want to fire-and-forget and poll manually, add `--no-wait`.

### Private image from ICR

Registry access secrets must exist before the image can be pulled. Create the
secret once per project:

```bash
# Create an ICR pull secret using an IAM API key
ibmcloud ce secret create \
  --name icr-pull-secret \
  --format registry \
  --server us.icr.io \
  --username iamapikey \
  --password $IBMCLOUD_API_KEY
```

Then reference it on the app:

```bash
ibmcloud ce application create \
  --name my-app \
  --image us.icr.io/my-namespace/my-image:latest \
  --registry-secret icr-pull-secret \
  --port 8080
```

The secret name must match exactly — typos here produce an `ImagePullBackOff`
equivalent that surfaces as `Application failed to reach Ready state`.

### Private image from an external registry (Docker Hub, GHCR, Quay)

```bash
ibmcloud ce secret create \
  --name ghcr-pull-secret \
  --format registry \
  --server ghcr.io \
  --username <github-username> \
  --password <personal-access-token>

ibmcloud ce application create \
  --name my-app \
  --image ghcr.io/org/repo:tag \
  --registry-secret ghcr-pull-secret \
  --port 8080
```

---

## Updating an application

```bash
ibmcloud ce application update \
  --name my-app \
  --image us.icr.io/my-namespace/my-image:v2 \
  --env NEW_VAR=value
```

**Critical `--wait` difference vs create:**

| Command | Default behaviour |
|---|---|
| `application create` | Waits (blocks) until Ready |
| `application update` | Returns immediately, update runs async |

Add `--wait` to `application update` if you need to confirm the new revision
reached Ready before proceeding (e.g., in a CI pipeline):

```bash
ibmcloud ce application update --name my-app --image ...:v2 --wait
```

---

## Scale configuration

Code Engine scales apps to zero by default. This is great for cost but means the
first request after idle hits a cold start (typically 2–10 s depending on image
size).

### Keeping one instance warm

```bash
ibmcloud ce application update --name my-app --min-scale 1
```

Use `--min-scale 1` for:
- Apps behind a load balancer health check (health checks fail during scale-to-zero)
- Latency-sensitive APIs where cold start is unacceptable
- Any app that cannot handle concurrent requests during initialisation

### Horizontal scaling bounds

```bash
ibmcloud ce application update \
  --name my-app \
  --min-scale 2 \
  --max-scale 50 \
  --scale-down-delay 120   # seconds to wait before scaling down
```

`--scale-down-delay` is useful for apps with expensive warm-up; prevents
thrashing when traffic is bursty.

### Concurrency

CE uses requests-per-instance concurrency (Knative model):

```bash
ibmcloud ce application update \
  --name my-app \
  --concurrency 80          # max concurrent requests per instance
  --concurrency-target 60   # target for scaling decisions (must be <= concurrency)
```

---

## Environment variables

### Inline (simple values)

```bash
ibmcloud ce application update \
  --name my-app \
  --env LOG_LEVEL=debug \
  --env PORT=8080
```

### From a configmap (non-sensitive config)

```bash
# Create configmap
ibmcloud ce configmap create --name app-config \
  --from-literal LOG_LEVEL=info \
  --from-literal REGION=us-south

# Bind all keys as env vars
ibmcloud ce application update \
  --name my-app \
  --env-from-configmap app-config
```

### From a secret (sensitive values)

```bash
# Create secret
ibmcloud ce secret create --name app-secrets \
  --format generic \
  --from-literal DB_PASSWORD=supersecret

# Bind all keys as env vars
ibmcloud ce application update \
  --name my-app \
  --env-from-secret app-secrets
```

Removing an env-from binding requires `--remove-env-from-configmap` or
`--remove-env-from-secret` — updating the source configmap/secret does NOT
require an app restart; CE injects the new values automatically on next
invocation.

---

## Visibility (public vs private)

```bash
# Default: publicly reachable on the internet
ibmcloud ce application create --name my-app --image ... --visibility public

# Reachable only within the CE project (service-to-service)
ibmcloud ce application create --name my-app --image ... --visibility project

# Reachable only within the IBM Cloud private network (VPC, Direct Link, etc.)
ibmcloud ce application create --name my-app --image ... --visibility private
```

Private-visibility apps get a DNS name in the `.private.us-south.codeengine.appdomain.cloud`
domain. Project-visibility apps get `.project.us-south.codeengine.appdomain.cloud`.
These are not reachable from the public internet.

---

## Traffic splitting between revisions

CE creates a new revision on every update. Traffic splitting lets you canary or
blue/green without extra infrastructure:

```bash
# List revisions
ibmcloud ce revision list --application my-app

# Split 10% to the new revision, 90% to the previous
ibmcloud ce application update \
  --name my-app \
  --traffic my-app-00002=10,my-app-00001=90
```

Percentages must sum to 100. Setting `--traffic my-app-00002=100` is a full
cutover.

---

## Useful inspection commands

```bash
# Get app status, URL, and current revision
ibmcloud ce application get --name my-app

# Tail live logs (useful for debugging startup failures)
ibmcloud ce application logs --name my-app --follow

# List all apps in the current project
ibmcloud ce application list

# Describe a specific revision
ibmcloud ce revision get --name my-app-00002
```

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| `Application failed to reach Ready state` | Image pull failure | Check `--registry-secret` name and credentials; verify image tag exists |
| App starts then immediately crashes | Process exits on startup | Check logs with `application logs --follow`; verify `--port` matches what the process listens on |
| Health check timeouts | Scale-to-zero cold start | Set `--min-scale 1` or increase probe timeout |
| `OOMKilled` in logs | Memory limit too low | Increase `--memory` (min 0.25G, max 32G) |
| 503 on first request after idle | Normal scale-from-zero behaviour | Expected; use `--min-scale 1` to eliminate |

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Create / update / delete application | Code Engine Developer |
| View application status and logs | Code Engine Reader |
| Create registry secrets | Code Engine Developer |
