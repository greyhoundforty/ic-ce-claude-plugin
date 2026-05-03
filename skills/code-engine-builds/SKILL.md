---
name: code-engine-builds
description: Use this skill when the user wants to build a container image from source code using IBM Cloud Code Engine, configure a build, run a build, or troubleshoot a failed build. Triggers on: 'build from source', 'source to image', 'CE build', 'buildrun', 'Buildpacks', 'Dockerfile build', 'build strategy', 'build config', 'push to ICR', 'build logs', 'build secret', 'private source repo', 'context directory', 'build failed'.
---

# Code Engine Builds

## What CE builds are (and when to use them)

Code Engine builds run source-to-image pipelines inside your CE project — no
external CI/CD required. CE pulls source from a Git repo (or a local upload),
builds a container image, and pushes it to a registry. The resulting image can
then be deployed as a CE application or job.

Use CE builds when:
- You want a single IBM Cloud tool chain without a separate CI system
- You need builds to run inside your VPC-connected project for network access
- You are prototyping and want `git push` → build → deploy in one place

Skip CE builds when you already have a mature CI/CD pipeline (GitHub Actions,
Tekton, etc.) — CE builds do not offer the full workflow features of a dedicated
CI system.

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## Build strategies: Buildpacks vs Dockerfile

CE supports two build strategies:

| Strategy | Use when | Notes |
|---|---|---|
| `buildpacks` | No Dockerfile; CE detects language and builds automatically | Supports Node.js, Python, Go, Java, Ruby, PHP; uses Cloud Native Buildpacks (CNB) |
| `dockerfile` | A `Dockerfile` exists in the source | Full control over the build; required for non-standard runtimes |

CE cannot auto-detect strategy from the source — you must specify `--strategy`.
When in doubt, start with `buildpacks`; fall back to `dockerfile` if the auto-detection
fails or you need custom OS packages.

---

## Registry setup (required before first build)

Builds must push the output image somewhere. For ICR:

```bash
# Create a namespace in ICR (one-time per region)
ibmcloud cr namespace-add my-namespace --resource-group my-rg

# Create a CE secret with ICR push credentials
ibmcloud ce secret create \
  --name icr-push-secret \
  --format registry \
  --server us.icr.io \
  --username iamapikey \
  --password $IBMCLOUD_API_KEY
```

The secret needs **write** access to the registry — the same API key used for
`ibmcloud login` works if the key has the `container-registry.registries.write`
IAM action.

---

## Creating a build configuration

### Buildpacks from a public Git repo

```bash
ibmcloud ce build create \
  --name my-app-build \
  --image us.icr.io/my-namespace/my-app:latest \
  --registry-secret icr-push-secret \
  --source https://github.com/my-org/my-repo \
  --strategy buildpacks \
  --size medium
```

### Dockerfile from a public Git repo

```bash
ibmcloud ce build create \
  --name my-app-build \
  --image us.icr.io/my-namespace/my-app:latest \
  --registry-secret icr-push-secret \
  --source https://github.com/my-org/my-repo \
  --strategy dockerfile \
  --dockerfile Dockerfile \
  --size medium
```

`--dockerfile` defaults to `Dockerfile` in the repo root. Specify a path
relative to `--context-dir` if your Dockerfile is elsewhere.

### Targeting a specific branch or commit

```bash
ibmcloud ce build create \
  --name my-app-build \
  --image us.icr.io/my-namespace/my-app:latest \
  --registry-secret icr-push-secret \
  --source https://github.com/my-org/my-repo \
  --revision main \            # branch name, tag, or commit SHA
  --strategy buildpacks \
  --size medium
```

### Monorepo: build from a subdirectory

```bash
ibmcloud ce build create \
  --name my-service-build \
  --image us.icr.io/my-namespace/my-service:latest \
  --registry-secret icr-push-secret \
  --source https://github.com/my-org/monorepo \
  --context-dir services/my-service \   # relative path within the repo
  --strategy dockerfile \
  --size medium
```

`--context-dir` sets both the Docker build context and the directory where CE
looks for the Dockerfile. All `COPY`/`ADD` paths in the Dockerfile are relative
to `--context-dir`.

---

## Build sizes

`--size` maps to CPU + memory allocated to the build pod:

| Size | CPU | Memory | Use for |
|---|---|---|---|
| `small` | 0.5 | 2G | Tiny projects, fast builds |
| `medium` | 1 | 4G | Most applications (default) |
| `large` | 2 | 8G | Heavy builds, large dependencies |
| `xlarge` | 4 | 16G | Very large monorepos, ML model packaging |

Start with `medium`. If the build OOMs or times out, increase to `large`.

---

## Private source repositories

For private GitHub / GitLab / Bitbucket repos, create an SSH secret first:

```bash
# Generate a deploy key (no passphrase)
ssh-keygen -t ed25519 -f /tmp/ce-deploy-key -N ""

# Add the public key to the repo as a deploy key (GitHub: Settings → Deploy keys)

# Create the CE SSH secret from the private key
ibmcloud ce secret create \
  --name github-ssh-secret \
  --format ssh \
  --key /tmp/ce-deploy-key

# Reference it in the build config
ibmcloud ce build create \
  --name my-private-build \
  --image us.icr.io/my-namespace/my-app:latest \
  --registry-secret icr-push-secret \
  --source git@github.com:my-org/my-private-repo.git \
  --git-repo-secret github-ssh-secret \
  --strategy buildpacks \
  --size medium
```

Use the SSH clone URL (`git@github.com:...`), not the HTTPS URL, when using an
SSH secret.

---

## Running a build

A build configuration is a reusable template. `buildrun` is a single execution of it:

```bash
# Trigger a build run from the config
ibmcloud ce buildrun submit --build my-app-build
```

Override image tag at submit time (useful for versioned tags):

```bash
ibmcloud ce buildrun submit \
  --build my-app-build \
  --image us.icr.io/my-namespace/my-app:v1.2.3
```

---

## Watching build progress

Build logs are the primary debugging tool — stream them immediately after submit:

```bash
# Get the name of the most recent build run
ibmcloud ce buildrun list --build my-app-build

# Stream logs (blocks until the build completes or fails)
ibmcloud ce buildrun logs --name my-app-build-run-abc12 --follow
```

One-liner to submit and tail logs in sequence:

```bash
ibmcloud ce buildrun submit --build my-app-build && \
  ibmcloud ce buildrun logs \
    --name $(ibmcloud ce buildrun list --build my-app-build --output json | \
             jq -r '.items[0].metadata.name') \
    --follow
```

---

## Inspecting build runs

```bash
# Status, duration, and failure reason for a specific run
ibmcloud ce buildrun get --name my-app-build-run-abc12

# List all runs for a build config
ibmcloud ce buildrun list --build my-app-build
```

A successful run shows `Succeeded`. A failed run shows `Failed` with a reason
field — always check `buildrun get` before diving into logs.

---

## Deploying the built image

After a successful build run, deploy the output image to a CE application:

```bash
# On first deploy
ibmcloud ce application create \
  --name my-app \
  --image us.icr.io/my-namespace/my-app:latest \
  --registry-secret icr-push-secret \
  --port 8080

# On subsequent builds — update the running app
ibmcloud ce application update \
  --name my-app \
  --image us.icr.io/my-namespace/my-app:latest \
  --wait
```

For a versioned tag workflow, pin the app to the exact tag produced by the build
rather than `:latest` to ensure rollbacks are clean.

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| `Failed to fetch source` | Private repo with no SSH secret | Add `--git-repo-secret` pointing to an SSH secret |
| `Failed to push image` | Registry secret lacks write perms | Verify the API key has `container-registry.registries.write`; re-create the secret |
| Buildpacks build fails with `no buildpack` | Language not detected | Add a language-specific file (e.g., `requirements.txt`, `go.mod`) or switch to `--strategy dockerfile` |
| `COPY` fails in Dockerfile | Wrong context directory | Check `--context-dir`; all paths in `COPY` are relative to it |
| Build OOMs | Not enough memory for the build | Increase `--size` to `large` or `xlarge` |
| Build times out | `--size small` too slow for deps | Increase `--size`; default timeout is 10 minutes |
| Buildrun stuck in `pending` | Project quota | Check project resource limits; wait for prior builds to finish |

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Create / update / delete build config | Code Engine Developer |
| Submit / delete build runs | Code Engine Developer |
| View build run status and logs | Code Engine Reader |
| Push to ICR | `Writer` role on Container Registry |
