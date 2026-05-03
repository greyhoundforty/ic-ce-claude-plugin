---
name: code-engine-jobs
description: Use this skill when the user wants to create, submit, monitor, or troubleshoot IBM Cloud Code Engine jobs or job runs. Triggers on: 'batch job', 'job run', 'array job', 'JOB_INDEX', 'jobrun submit', 'jobrun resubmit', 'jobrun logs', 'run to completion', 'parallel job', 'job definition', 'job retry', 'job environment variable'.
---

# Code Engine Jobs

## Prerequisites for every session

CE project context is **not sticky across logins**. Always run both steps before
any CE command:

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## Job definition vs job run

These are two distinct resources — a common source of confusion:

| Resource | What it is |
|---|---|
| **Job definition** (`job`) | A reusable template: image, CPU, memory, env vars, retry policy |
| **Job run** (`jobrun`) | A single execution of a job definition (or a one-off run without a definition) |

You do not need a job definition to run a job. You can submit a `jobrun` directly
with `--image` and it runs once. Job definitions are useful when you run the same
workload repeatedly and want a stable, named configuration to resubmit.

---

## Creating a job definition

```bash
ibmcloud ce job create \
  --name my-job \
  --image us.icr.io/my-namespace/my-worker:latest \
  --registry-secret icr-pull-secret \
  --cpu 1 \
  --memory 4G \
  --maxexecutiontime 3600 \
  --retrylimit 3
```

Key parameters:

| Flag | Purpose | Default |
|---|---|---|
| `--cpu` | vCPU per instance | 1 |
| `--memory` | Memory per instance | 4G |
| `--maxexecutiontime` | Seconds before the run is killed | 7200 |
| `--retrylimit` | Times CE retries a failed instance | 3 |
| `--instances` | Number of parallel instances (non-array) | 1 |

---

## Submitting a job run

### From a job definition

```bash
ibmcloud ce jobrun submit --job my-job
```

This inherits all settings from the definition. Override individual settings
at submit time without modifying the definition:

```bash
ibmcloud ce jobrun submit \
  --job my-job \
  --cpu 2 \
  --memory 8G \
  --env BATCH_SIZE=500
```

### One-off run (no definition)

```bash
ibmcloud ce jobrun submit \
  --name my-one-off-run \
  --image us.icr.io/my-namespace/my-worker:latest \
  --registry-secret icr-pull-secret \
  --cpu 1 \
  --memory 2G
```

---

## Array jobs

Array jobs run the same image across multiple parallel instances, each receiving
a unique index. This is the primary pattern for parallelising batch workloads in
CE (e.g., processing shards of a dataset, running parameter sweeps).

### Submitting an array job

```bash
ibmcloud ce jobrun submit \
  --job my-job \
  --array-indices "0-99"    # launches 100 parallel instances (indices 0 through 99)
```

Other index range formats:

```bash
--array-indices "1,3,5,7"       # four specific indices
--array-indices "0-9,20-29"     # two ranges, 20 instances total
```

### Consuming the index in your code

CE injects the instance index as the `JOB_INDEX` environment variable. Your
application code reads it to determine which slice of work to process:

```python
import os

job_index = int(os.environ["JOB_INDEX"])
total_jobs = int(os.environ.get("ARRAY_SIZE", 1))

# Example: divide a list of records into equal slices
records_per_job = total_records // total_jobs
start = job_index * records_per_job
end = start + records_per_job

process_records(records[start:end])
```

CE also injects `ARRAY_SIZE` (total number of instances) automatically when
`--array-indices` is used.

### Additional injected environment variables

| Variable | Value |
|---|---|
| `JOB_INDEX` | This instance's index (e.g., `0`, `42`) |
| `ARRAY_SIZE` | Total instances in the array |
| `JOB_NAME` | Name of the job definition |
| `JOBRUN_NAME` | Name of this specific job run |

---

## Monitoring job runs

```bash
# List all job runs in the project (most recent first)
ibmcloud ce jobrun list

# Get status of a specific run — shows instance-level detail
ibmcloud ce jobrun get --name my-job-run-abc12

# Tail logs from all instances of a run
ibmcloud ce jobrun logs --name my-job-run-abc12 --follow

# Logs from a specific instance index
ibmcloud ce jobrun logs --name my-job-run-abc12 --instance my-job-run-abc12-0-0
```

Instance names follow the pattern `<jobrun-name>-<index>-<attempt>`. The attempt
suffix increments with each retry.

---

## Resubmitting a job run

`jobrun resubmit` clones an existing run (same settings, new execution):

```bash
# Resubmit the most recent run of a job definition
ibmcloud ce jobrun resubmit --job my-job

# Resubmit a specific previous run by name
ibmcloud ce jobrun resubmit --jobrun my-job-run-abc12
```

Useful in CI pipelines for retry-on-failure without re-specifying all parameters.

---

## Retry behaviour and exit codes

CE retries failed instances up to `--retrylimit` times (default 3). An instance
is considered failed if it exits with a non-zero exit code.

**Exit code conventions:**

| Exit code | Meaning |
|---|---|
| `0` | Success — instance complete |
| Non-zero | Failure — CE will retry up to the limit |
| `1` | Generic application error |

Design your job code to exit `0` only on genuine success. Partial failures (e.g.,
one shard failed to process) should exit non-zero so CE retries that instance
rather than silently losing data.

After all retries are exhausted, the job run transitions to `failed` status. The
run is not automatically deleted — logs remain available for post-mortem.

---

## Environment variables and secrets in jobs

Jobs support the same env-from patterns as applications:

```bash
# Bind a whole secret as env vars
ibmcloud ce job update \
  --name my-job \
  --env-from-secret my-db-secret

# Bind a whole configmap as env vars
ibmcloud ce job update \
  --name my-job \
  --env-from-configmap my-job-config

# Mount a secret as a volume (for file-based credential patterns)
ibmcloud ce job update \
  --name my-job \
  --mount-secret /secrets=my-tls-secret
```

---

## Cleaning up job runs

CE retains completed job run records and logs indefinitely (until you delete them).
For high-frequency jobs this can accumulate quickly:

```bash
# Delete a specific job run
ibmcloud ce jobrun delete --name my-job-run-abc12

# Delete all runs for a job definition older than N days
# (no built-in flag — pipe through a loop)
ibmcloud ce jobrun list --job my-job --output json | \
  jq -r '.items[] | select(.metadata.creationTimestamp < "2025-01-01") | .metadata.name' | \
  xargs -I{} ibmcloud ce jobrun delete --name {} --force
```

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| All instances fail immediately | Image pull failure | Verify `--registry-secret` and image tag |
| `JOB_INDEX` not set | Run submitted without `--array-indices` | Non-array runs don't inject `JOB_INDEX`; guard with `os.environ.get("JOB_INDEX", "0")` |
| Some instances fail, others succeed | Application logic error in specific index | Check per-instance logs; look for index-specific data issues |
| Run stuck in `pending` | Resource quota exhausted | Check project quota; reduce `--instances` or `--array-indices` range |
| Run killed before completion | `--maxexecutiontime` too short | Increase the limit; default is 7200 s (2 hours) |
| All retries exhausted, run `failed` | Persistent application error | Check logs from the last attempt (`-<attempt>` suffix on instance name) |

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Create / update / delete job definition | Code Engine Developer |
| Submit / delete job runs | Code Engine Developer |
| View job run status and logs | Code Engine Reader |
