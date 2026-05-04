---
name: code-engine-datastores
description: Use this skill when the user wants to use IBM Cloud Object Storage as persistent storage or a datastore from Code Engine, or when configuring HMAC credentials, COS FUSE mounts, or COS endpoints for apps and jobs. Triggers on: 'persistent storage', 'COS datastore', 'COS mount', 'FUSE mount', 'HMAC credentials', 'COS_ENDPOINTS', 'direct endpoint', 'private endpoint', 'persistentdatastore', 'mount bucket', 'COS HMAC', 's3fs', 'object storage from CE', 'write to COS from job', 'read from COS'.
---

# Code Engine Datastores (COS Persistent Storage)

## What persistent storage means in Code Engine

CE containers are ephemeral — local filesystem writes are lost when the
instance is recycled. The only native persistent storage option in CE is
**IBM Cloud Object Storage (COS) bucket mounts** via FUSE (s3fs). There is
no NFS, block volume, or EFS equivalent.

For most use cases the right pattern is:

| Pattern | Use when |
|---|---|
| **COS SDK / API calls** | App reads/writes objects programmatically (most common) |
| **COS FUSE mount (`persistentdatastore`)** | App expects a POSIX filesystem path; loading large ML models; read-heavy analytics |
| **Service binding (`ibmcloud ce application bind`)** | Inject COS credentials as env vars without managing secrets manually |

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## HMAC vs IAM — which credential type to use

| Scenario | Use |
|---|---|
| IBM COS SDK (ibm-cos-sdk-python, ibm-cos-sdk-js) | **IAM** (`apikey` + automatic token refresh) |
| S3-compatible SDK (boto3, aws-sdk, s3cmd) | **HMAC** (`access_key_id` + `secret_access_key`) |
| COS FUSE mount (`persistentdatastore`) | **HMAC** required — s3fs cannot use IAM tokens |
| CE service binding (default) | **IAM** (auto-generated credential) |
| CE service binding with HMAC | **HMAC** — create the service key with `{"HMAC":true}` first |

### Creating HMAC credentials

```bash
# Create a service key with HMAC enabled
ibmcloud resource service-key-create cos-hmac-key Writer \
  --instance-name my-cos-instance \
  --parameters '{"HMAC":true}'

# View the key to get the HMAC values
ibmcloud resource service-key cos-hmac-key
```

The resulting credential JSON includes both IAM and HMAC fields:

```json
{
  "apikey": "...",
  "cos_hmac_keys": {
    "access_key_id": "347aa3a4b34344f8bc7c7cccdf856e4c",
    "secret_access_key": "gvurfb82712ad14W7a7915h763a6i87155d30a1234364f61"
  },
  "resource_instance_id": "crn:v1:bluemix:public:cloud-object-storage:global:..."
}
```

---

## COS endpoints — resolving the right hostname

`COS_ENDPOINTS` (injected by a service binding) is **a URL, not inline JSON**.
You must fetch it at runtime to resolve actual hostnames:

```python
import os, requests

endpoints_url = os.environ["COS_ENDPOINTS"]
# e.g. "https://control.cloud-object-storage.cloud.ibm.com/v2/endpoints"

eps = requests.get(endpoints_url).json()
direct_endpoint = eps["service-endpoints"]["regional"]["us-south"]["direct"]["us-south"]
# → "s3.direct.us-south.cloud-object-storage.appdomain.cloud"
```

Cache this value at startup — it rarely changes but the extra HTTP call on
every request adds latency.

### Choosing the right endpoint from Code Engine

| Endpoint type | Pattern | When to use |
|---|---|---|
| `public` | `s3.us-south.cloud-object-storage.appdomain.cloud` | Avoid — bandwidth charges, slower |
| `private` | `s3.private.us-south.cloud-object-storage.appdomain.cloud` | Standard CE (no VPC attachment) |
| `direct` | `s3.direct.us-south.cloud-object-storage.appdomain.cloud` | VPC-connected CE projects |

**Counter-intuitive rule**: standard CE (not VPC-connected) uses the `private`
endpoint. VPC-connected CE projects **must** use the `direct` endpoint — using
`private` from a VPC-attached project will fail to route. Public endpoints work
from both but incur egress charges and are slower.

---

## Using the IBM COS SDK (IAM auth)

```python
import os, json, ibm_boto3
from ibm_botocore.client import Config

# Credentials from service binding --prefix COS
api_key = os.environ["COS_APIKEY"]
resource_crn = os.environ["COS_RESOURCE_INSTANCE_ID"]

# Resolve the direct endpoint (for VPC-connected CE) or private (standard CE)
import requests
eps = requests.get(os.environ["COS_ENDPOINTS"]).json()
endpoint = eps["service-endpoints"]["regional"]["us-south"]["private"]["us-south"]

cos = ibm_boto3.client(
    "s3",
    ibm_api_key_id=api_key,
    ibm_service_instance_id=resource_crn,
    config=Config(signature_version="oauth"),
    endpoint_url=f"https://{endpoint}",
)

# Write an object
cos.put_object(Bucket="my-bucket", Key="output/result.json", Body=json.dumps(result))

# Read an object
obj = cos.get_object(Bucket="my-bucket", Key="input/data.csv")
data = obj["Body"].read().decode("utf-8")
```

---

## Using boto3 (HMAC auth, S3-compatible)

```python
import os, boto3
from botocore.client import Config

cos = boto3.client(
    "s3",
    aws_access_key_id=os.environ["COS_HMAC_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["COS_HMAC_SECRET_ACCESS_KEY"],
    endpoint_url="https://s3.private.us-south.cloud-object-storage.appdomain.cloud",
    config=Config(signature_version="s3v4"),
    region_name="us-south",
)

cos.upload_file("/tmp/output.parquet", "my-bucket", "results/output.parquet")
```

Store HMAC keys in a CE secret and inject via `--env-from-secret`:

```bash
ibmcloud ce secret create \
  --name cos-hmac \
  --format generic \
  --from-literal COS_HMAC_ACCESS_KEY_ID=<access-key> \
  --from-literal COS_HMAC_SECRET_ACCESS_KEY=<secret-key>

ibmcloud ce application update \
  --name my-app \
  --env-from-secret cos-hmac
```

---

## COS FUSE mounts (persistentdatastore)

Mounts a COS bucket (or a prefix within it) as a directory inside the
container. Uses s3fs under the hood. **HMAC credentials required.**

### Step 1 — Create the HMAC secret

```bash
ibmcloud ce secret create \
  --name cos-hmac-secret \
  --format hmac \
  --access-key-id <COS_HMAC_ACCESS_KEY_ID> \
  --secret-access-key <COS_HMAC_SECRET_ACCESS_KEY>
```

The `--format hmac` secret type is distinct from `--format generic` — CE uses
it specifically to configure the s3fs mount.

### Step 2 — Create the persistent data store

```bash
ibmcloud ce persistentdatastore create \
  --name my-pds \
  --cos-bucket-name my-data-bucket \
  --cos-access-secret cos-hmac-secret
```

### Step 3 — Mount when creating or updating an app or job

```bash
# Mount the whole bucket at /mnt/data
ibmcloud ce application create \
  --name my-app \
  --image us.icr.io/my-ns/my-app:latest \
  --mount-data-store /mnt/data=my-pds

# Mount only a prefix within the bucket
ibmcloud ce application update \
  --name my-app \
  --mount-data-store /mnt/models=my-pds:models/v2/

# Two mounts (maximum per workload)
ibmcloud ce application update \
  --name my-app \
  --mount-data-store /mnt/input=my-pds:input/ \
  --mount-data-store /mnt/output=my-pds:output/
```

`--mount-data-store` syntax: `<container-path>=<pds-name>[:<bucket-prefix>]`

### Managing persistent data stores

```bash
ibmcloud ce persistentdatastore list
ibmcloud ce persistentdatastore get    --name my-pds
ibmcloud ce persistentdatastore delete --name my-pds
```

---

## FUSE mount limitations

COS via s3fs is object storage pretending to be a filesystem. The mismatch
causes several sharp edges:

| Limitation | Detail |
|---|---|
| **Max 2 mounts per workload** | Hard limit per app or job definition |
| **No atomic rename** | Rename = copy + delete; not atomic, data loss possible during failures |
| **No hard links** | `os.link()` will fail |
| **Eventual consistency** | Writes by other processes may not be immediately visible through the mount |
| **No concurrent write safety** | Multiple CE instances writing to the same path simultaneously causes data corruption |
| **High first-byte latency** | Object storage round-trips; poor for small random I/O |
| **Full object rewrite on append** | Appending to a file rewrites the entire object |

**Best use cases for FUSE mounts:**
- Loading large read-only ML models at startup (read once, cache in memory)
- Batch jobs that write one large output file sequentially
- Jobs where exactly one instance writes to a given path at a time

**Avoid FUSE mounts for:**
- Databases or anything requiring atomic writes
- High-concurrency write patterns
- Small files with frequent random access

---

## Service binding with HMAC keys injected

To get HMAC keys via a service binding instead of a manually created secret:

```bash
# 1. Create the COS service key with HMAC enabled
ibmcloud resource service-key-create cos-hmac-key Writer \
  --instance-name my-cos-instance \
  --parameters '{"HMAC":true}'

# 2. Bind to the app using that specific credential
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-cos-instance \
  --service-credential cos-hmac-key \
  --prefix COS

# App now receives:
# COS_APIKEY
# COS_COS_HMAC_KEYS_ACCESS_KEY_ID   (note the nested key flattening)
# COS_COS_HMAC_KEYS_SECRET_ACCESS_KEY
# COS_RESOURCE_INSTANCE_ID
# COS_ENDPOINTS
```

The nested JSON keys are flattened with underscores — the HMAC key env var
names are longer than you'd expect. Inspect the actual injected names with
`ibmcloud ce secret get` on the service-access secret CE creates.

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| `Connection refused` or timeout hitting COS from VPC-connected CE | Using `private` endpoint instead of `direct` | Switch to `s3.direct.<region>.cloud-object-storage.appdomain.cloud` |
| `COS_ENDPOINTS` parse error | Treating the field as inline JSON | Fetch `https://control.cloud-object-storage.cloud.ibm.com/v2/endpoints` at runtime |
| FUSE mount fails to start | Secret not in `hmac` format | Re-create secret with `--format hmac` (not `--format generic`) |
| Data corruption on FUSE mount | Multiple instances writing same path | Redesign to write to unique paths per instance (e.g. include `JOB_INDEX`) |
| boto3 `SignatureDoesNotMatch` | Using signature version `s3` instead of `s3v4` | Set `Config(signature_version="s3v4")` |
| HMAC keys missing from binding | Service key created without `{"HMAC":true}` | Delete and recreate the service key with the HMAC parameter |
| `ibm_boto3` auth fails | Using HMAC config with IAM SDK | Switch to `signature_version="oauth"` and `ibm_api_key_id` |

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Create / update / delete persistent data stores | Code Engine Developer |
| Mount persistent data store to app or job | Code Engine Developer |
| Create COS service credentials with HMAC | `Editor` on COS instance |
| Read / write objects in COS bucket | COS `Writer` service role on the bucket |
