---
name: code-engine-observability
description: Use this skill when the user wants to view logs, set up log forwarding, monitor metrics, or troubleshoot a running IBM Cloud Code Engine application or job. Triggers on: 'CE logs', 'application logs', 'job logs', 'log forwarding', 'LogDNA', 'IBM Log Analysis', 'platform logs', 'CE metrics', 'IBM Cloud Monitoring', 'Sysdig', 'observability', 'debug app', 'why is my app failing', 'check CE logs'.
---

# Code Engine Observability

## Logging overview

CE provides two complementary logging mechanisms:

| Mechanism | What it gives you | Retention |
|---|---|---|
| **CLI streaming** (`ibmcloud ce ... logs`) | Live or recent stdout/stderr from a running instance | Short-term (minutes to hours); not persistent |
| **IBM Log Analysis (platform logs)** | All CE logs forwarded to a managed logging instance | Configurable (7–30 days depending on plan) |

For development and quick debugging, CLI streaming is faster. For production,
always configure platform log forwarding — CLI logs vanish once an instance
is recycled.

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## CLI log streaming

### Application logs

```bash
# Stream live logs from the current revision (follows new output)
ibmcloud ce application logs --name my-app --follow

# Dump recent logs without following
ibmcloud ce application logs --name my-app

# Logs from a specific instance (when multiple replicas are running)
ibmcloud ce application logs --name my-app --instance my-app-00003-deployment-abc12-xyz98

# Logs from a specific revision
ibmcloud ce application logs --name my-app --revision my-app-00003
```

Get instance names from:

```bash
ibmcloud ce application get --name my-app
# Instances are listed in the output under "Instances"
```

### Job run logs

```bash
# Stream all instance logs for a job run
ibmcloud ce jobrun logs --name my-job-run-abc12 --follow

# Logs from a specific array job instance
ibmcloud ce jobrun logs --name my-job-run-abc12 --instance my-job-run-abc12-2-0
```

Instance name pattern: `<jobrun-name>-<index>-<attempt>`. The attempt suffix
(`-0`, `-1`, etc.) increments on retry — check the highest attempt number for
the most recent failure reason.

### Build run logs

```bash
ibmcloud ce buildrun logs --name my-build-run-abc12 --follow
```

Build logs are essential for diagnosing `Failed` build runs. The Buildpacks
output is verbose — look for lines beginning with `ERROR` or `failed to` to
find the root cause quickly.

---

## Platform log forwarding (IBM Log Analysis)

Platform log forwarding sends all CE stdout/stderr to an IBM Log Analysis
(formerly LogDNA) instance in the same region. This must be configured per
CE project.

### Step 1 — Provision an IBM Log Analysis instance

```bash
ibmcloud resource service-instance-create my-log-instance \
  logdna standard us-south \
  -g my-resource-group
```

Or use an existing Log Analysis instance. The instance must be in the **same
region** as the CE project.

### Step 2 — Enable platform logs on the Log Analysis instance

In the IBM Cloud console: **Observability → Logging → my-log-instance →
Configure platform logs → Enable**

Only one Log Analysis instance per region can receive platform logs. If another
instance is already configured for the region, CE logs will go there.

### Step 3 — Configure log forwarding in the CE project

```bash
ibmcloud ce project update \
  --name my-project \
  --log-analysis-enable \
  --log-analysis-ingestion-key <ingestion-key>
```

Get the ingestion key from the Log Analysis dashboard:
**Log Analysis instance → Actions menu → View ingestion key**

After enabling, all new log output from apps and jobs in the project is
forwarded. Existing running instances start forwarding immediately — no restart
required.

### Verifying forwarding is active

```bash
ibmcloud ce project get --name my-project
# Look for "Log Analysis" in the output — should show "Enabled"
```

---

## Querying logs in IBM Log Analysis

Log Analysis uses Lucene query syntax. Useful CE-specific filters:

```
# Filter by app name
_app:my-app

# Filter by job run
_app:my-job-run-abc12

# Filter by CE project ID
ibm-ce-projectid:<project-uuid>

# Filter by log level (if your app emits structured JSON logs with a "level" field)
level:error

# Combine filters
_app:my-app level:error
```

Get the project UUID from:
```bash
ibmcloud ce project get --name my-project --output json | jq -r '.metadata.uid'
```

---

## Metrics with IBM Cloud Monitoring (Sysdig)

CE emits platform metrics to IBM Cloud Monitoring automatically — no agent
installation needed.

### Available CE metrics

| Metric | Description |
|---|---|
| `ibm_codeengine_application_actual_instances` | Current running instance count |
| `ibm_codeengine_application_requested_instances` | Target instance count (what the autoscaler wants) |
| `ibm_codeengine_application_revision_requestcount` | Requests per second per revision |
| `ibm_codeengine_application_revision_responsetime` | P50/P95/P99 response time |
| `ibm_codeengine_jobruns_succeeded` | Successful job run count |
| `ibm_codeengine_jobruns_failed` | Failed job run count |

### Enabling metrics

IBM Cloud Monitoring must be provisioned in the same region:

```bash
ibmcloud resource service-instance-create my-monitoring \
  sysdig-monitor graduated-tier us-south \
  -g my-resource-group
```

CE metrics appear automatically in the Monitoring instance under the
**IBM Code Engine** dashboard (pre-built; search in the dashboard library).

### Useful alert thresholds

| Alert | Condition | Why |
|---|---|---|
| Cold start spike | `requested_instances` >> `actual_instances` for > 30s | Indicates traffic burst overwhelming scale-out speed |
| High error rate | `responsetime` P99 > 5s | Upstream degradation or memory pressure |
| Job failure rate | `jobruns_failed` > 0 in a period | Critical batch job failures need immediate attention |

---

## Structured logging recommendations

CE captures all stdout/stderr — no log agent configuration needed. To get
maximum value from Log Analysis filtering, emit JSON logs:

```python
import json, sys, datetime

def log(level, message, **kwargs):
    entry = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "level": level,
        "message": message,
        **kwargs
    }
    print(json.dumps(entry), flush=True)

log("info", "Processing batch", job_index=int(os.environ.get("JOB_INDEX", 0)))
log("error", "DB connection failed", error=str(e), retry_attempt=attempt)
```

Using `flush=True` (or equivalent) is important in CE — logs are line-buffered
and unflushed output can be lost if the container is killed before flushing.

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Stream app / job / build logs via CLI | Code Engine Reader |
| Configure platform log forwarding on a CE project | Code Engine Manager |
| View logs in IBM Log Analysis | Log Analysis `Reader` platform role |
| Provision IBM Log Analysis instance | `Editor` on IBM Log Analysis service |
| View metrics in IBM Cloud Monitoring | Monitoring `Viewer` platform role |
| Provision IBM Cloud Monitoring instance | `Editor` on IBM Cloud Monitoring service |

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| `ibmcloud ce application logs` returns nothing | App scaled to zero — no running instances | Send a request to wake the app, then stream logs |
| Logs appear in CLI but not in Log Analysis | Platform log forwarding not configured | Run `ibmcloud ce project update --log-analysis-enable ...` |
| Log Analysis shows CE logs from wrong project | Multiple CE projects in same region share one Log Analysis | Filter by `ibm-ce-projectid:<uuid>` in Log Analysis |
| Build logs cut off mid-stream | `--follow` timeout | Re-run `buildrun logs --follow`; large builds can exceed the CLI streaming window |
| Job logs missing for some indices | Log Analysis ingestion lag | Wait 30–60 s; logs are forwarded near-real-time but not instantaneous |
| Metrics not appearing in Monitoring | Monitoring instance in wrong region | CE metrics only flow to a Monitoring instance in the same region |
