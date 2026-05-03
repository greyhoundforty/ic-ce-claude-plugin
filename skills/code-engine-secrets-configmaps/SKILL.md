---
name: code-engine-secrets-configmaps
description: Use this skill when the user wants to create, update, or bind secrets or configmaps in IBM Cloud Code Engine. Triggers on: 'CE secret', 'configmap', 'env-from-secret', 'env-from-configmap', 'mount secret', 'generic secret', 'registry secret', 'SSH secret', 'TLS secret', 'service-access secret', 'secret rotation', 'bind config to app', 'bind config to job'.
---

# Code Engine Secrets and ConfigMaps

## When to use each

| Resource | Use for |
|---|---|
| **ConfigMap** | Non-sensitive configuration: feature flags, region names, URLs, log levels |
| **Secret** | Sensitive values: passwords, API keys, tokens, TLS certs, SSH keys |

CE treats both as key-value stores that can be injected as environment variables
or mounted as files. The only practical difference is that secret values are
base64-encoded at rest and redacted in CLI output.

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## ConfigMaps

### Creating a configmap

```bash
# From literal key-value pairs
ibmcloud ce configmap create \
  --name app-config \
  --from-literal LOG_LEVEL=info \
  --from-literal REGION=us-south \
  --from-literal FEATURE_NEW_UI=false

# From a .env file
ibmcloud ce configmap create \
  --name app-config \
  --from-env-file ./config/app.env

# From individual files (each filename becomes the key)
ibmcloud ce configmap create \
  --name app-config \
  --from-file ./config/settings.json
```

### Updating a configmap

```bash
# Add or overwrite a key
ibmcloud ce configmap update \
  --name app-config \
  --from-literal LOG_LEVEL=debug

# Remove a key
ibmcloud ce configmap update \
  --name app-config \
  --remove-literal LOG_LEVEL
```

Apps and jobs bound with `--env-from-configmap` pick up updates **without a
restart** — CE re-injects the values on each invocation. This makes configmaps
the right choice for runtime toggles.

### Inspecting a configmap

```bash
ibmcloud ce configmap get --name app-config
ibmcloud ce configmap list
```

---

## Secrets

### Secret formats

CE has six secret formats, each with different required fields:

| Format | Use for | Key flags |
|---|---|---|
| `generic` | Arbitrary key-value pairs (passwords, tokens) | `--from-literal`, `--from-file` |
| `registry` | Container image pull/push credentials | `--server`, `--username`, `--password` |
| `ssh` | Git repository access (deploy keys) | `--key` (path to private key file) |
| `tls` | Custom domain TLS certificates | `--cert`, `--key` |
| `service-access` | IBM Cloud service bindings (auto-managed) | Created by CE automatically |
| `basic-auth` | HTTP basic authentication | `--username`, `--password` |

### Generic secret

```bash
ibmcloud ce secret create \
  --name db-credentials \
  --format generic \
  --from-literal DB_HOST=postgres.internal \
  --from-literal DB_PASSWORD=supersecret \
  --from-literal DB_USER=myapp
```

### Registry secret (for image pull/push)

```bash
# ICR
ibmcloud ce secret create \
  --name icr-pull-secret \
  --format registry \
  --server us.icr.io \
  --username iamapikey \
  --password $IBMCLOUD_API_KEY

# Docker Hub
ibmcloud ce secret create \
  --name dockerhub-secret \
  --format registry \
  --server https://index.docker.io/v1/ \
  --username <dockerhub-username> \
  --password <access-token>
```

### SSH secret (for private Git repos)

```bash
ibmcloud ce secret create \
  --name github-deploy-key \
  --format ssh \
  --key /path/to/private-key
```

### TLS secret (for custom domains)

```bash
ibmcloud ce secret create \
  --name my-domain-tls \
  --format tls \
  --cert /path/to/tls.crt \
  --key /path/to/tls.key
```

The cert file must contain the full chain (leaf + intermediates). CE validates
the cert/key pair at creation time and rejects mismatches.

### Updating a secret

```bash
# Add or overwrite a key
ibmcloud ce secret update \
  --name db-credentials \
  --from-literal DB_PASSWORD=newpassword
```

Secret updates propagate to running apps **without a restart** for env-from
bindings. Volume-mounted secrets require a pod restart to reflect the new value —
this is a CE limitation (the mounted file is not updated live).

---

## Binding to applications and jobs

### As environment variables (env-from)

Injects all keys from the secret or configmap as individual env vars:

```bash
# Bind to an app
ibmcloud ce application update \
  --name my-app \
  --env-from-secret db-credentials \
  --env-from-configmap app-config

# Bind to a job definition
ibmcloud ce job update \
  --name my-job \
  --env-from-secret db-credentials \
  --env-from-configmap app-config
```

### As a mounted volume (file-based access)

Mounts each key as a file under the specified path. Useful for TLS certs,
SSH keys, or config files that the application reads from disk:

```bash
ibmcloud ce application update \
  --name my-app \
  --mount-secret /secrets=my-tls-secret \
  --mount-configmap /config=app-config
```

Each key in the secret/configmap becomes a file. For `my-tls-secret` with keys
`tls.crt` and `tls.key`, you get `/secrets/tls.crt` and `/secrets/tls.key`.

### Removing a binding

```bash
ibmcloud ce application update \
  --name my-app \
  --remove-env-from-secret db-credentials \
  --remove-env-from-configmap app-config \
  --remove-mount-secret /secrets
```

Forgetting the `--remove-*` flag and instead just removing the secret itself
will leave a dangling reference that causes the app to fail on next start.

---

## Secret rotation pattern

CE does not have built-in secret rotation, but the live-reload behaviour of
env-from bindings makes rotation straightforward:

```bash
# 1. Update the secret with the new credential
ibmcloud ce secret update \
  --name db-credentials \
  --from-literal DB_PASSWORD=newpassword

# 2. No restart needed for env-from apps — new invocations get the new value
# 3. For volume-mounted secrets, restart the app to pick up the new file
ibmcloud ce application update --name my-app --force-restart
```

For zero-downtime rotation of volume-mounted secrets, update the secret then
do a rolling restart via an image update (`application update --image <same-image>`
with `--wait`).

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| App fails to start with `secret not found` | Binding references a deleted secret | Re-create the secret or remove the binding |
| Volume-mounted secret not updating | File mount doesn't hot-reload | Restart the app after secret update |
| TLS secret creation fails | Cert/key mismatch or incomplete chain | Verify with `openssl verify -CAfile chain.pem cert.pem` |
| `env-from` overwrites an inline `--env` | env-from keys shadow same-named inline vars | Rename the key in the configmap/secret or use inline `--env` for the override |
| Registry secret fails auth | API key lacks Container Registry IAM action | Assign `Reader` (pull) or `Writer` (push) role on Container Registry |
