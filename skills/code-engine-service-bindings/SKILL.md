---
name: code-engine-service-bindings
description: Use this skill when the user wants to bind an IBM Cloud service to a Code Engine application or job. Triggers on: 'service binding', 'bind COS', 'bind Cloudant', 'bind Event Streams', 'bind PostgreSQL', 'bind service instance', 'service credentials', 'binding prefix', 'CE binding create', 'resource binding', 'VCAP_SERVICES', 'service access secret'.
---

# Code Engine Service Bindings

## What service bindings are

A CE service binding connects a CE application or job to an IBM Cloud service
instance (COS, Cloudant, PostgreSQL, Event Streams, etc.) by automatically
creating service credentials and injecting them as environment variables.

Under the hood, CE:
1. Creates an IBM Cloud service credential (IAM key or resource key) for the service instance
2. Stores the credentials in a `service-access` format secret inside the CE project
3. Injects all credential fields as env vars into the bound app or job

The app receives a flat set of env vars — no `VCAP_SERVICES` JSON parsing needed
(unlike Cloud Foundry). Each field in the credential JSON becomes its own
`PREFIX_FIELDNAME` env var.

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

Your IBM Cloud account must have an existing service instance to bind. CE cannot
create the service instance — only bind to one that already exists.

---

## Creating a binding

### Basic syntax

```bash
ibmcloud ce application bind \
  --name <app-name> \
  --service-instance <service-instance-name> \
  --prefix <ENV_VAR_PREFIX>
```

`--prefix` is required and controls the env var name prefix. Without it the
binding is created but all credential fields land with unpredictable names.
Always set a meaningful, uppercase prefix.

### Bind a COS instance to an app

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-cos-instance \
  --prefix COS
```

This injects env vars like `COS_APIKEY`, `COS_RESOURCE_INSTANCE_ID`,
`COS_ENDPOINTS`, etc. — the exact fields depend on the service credential
structure of the service type.

### Bind to a job definition

```bash
ibmcloud ce job bind \
  --name my-job \
  --service-instance my-cos-instance \
  --prefix COS
```

### Specifying a service credential role

By default CE creates a `Writer` credential. Override with `--role`:

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-cloudant-instance \
  --prefix CLOUDANT \
  --role Reader
```

Available roles depend on the service. Common values: `Reader`, `Writer`,
`Manager`. Check `ibmcloud resource service-roles <service-name>` for the full
list per service.

### Binding to an existing credential (instead of creating a new one)

If you already created a service credential manually and want CE to use it:

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-cos-instance \
  --service-credential my-existing-credential \
  --prefix COS
```

---

## Viewing bindings

```bash
# List all bindings for an app
ibmcloud ce application get --name my-app
# Look for the "Service Bindings" section in the output

# List all service bindings in the project
ibmcloud ce binding list

# Get detail on a specific binding (shows the secret name)
ibmcloud ce binding get --name <binding-name>
```

The binding creates a `service-access` format secret automatically — you can
inspect its contents:

```bash
ibmcloud ce secret get --name <service-access-secret-name>
```

---

## Common service binding patterns

### Cloud Object Storage

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-cos-instance \
  --prefix COS \
  --role Writer

# App receives:
# COS_APIKEY             — IAM API key for authenticating to COS
# COS_RESOURCE_INSTANCE_ID — CRN of the COS instance
# COS_ENDPOINTS          — JSON blob with all regional/direct endpoints
```

For the COS SDK, use `COS_APIKEY` for authentication and parse `COS_ENDPOINTS`
to get the correct endpoint for your bucket's region. The direct endpoint
(e.g., `s3.direct.us-south.cloud-object-storage.appdomain.cloud`) is free
within IBM Cloud — always prefer it over the public endpoint.

### Cloudant / CouchDB

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-cloudant-instance \
  --prefix CLOUDANT \
  --role Manager

# App receives:
# CLOUDANT_URL      — HTTPS endpoint for the Cloudant instance
# CLOUDANT_APIKEY   — IAM API key
# CLOUDANT_USERNAME — Legacy credentials (may be present on older instances)
# CLOUDANT_PASSWORD — Legacy credentials (may be present on older instances)
```

Prefer IAM auth (`CLOUDANT_APIKEY`) over legacy username/password on all new
integrations.

### IBM Event Streams (Kafka)

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-eventstreams-instance \
  --prefix KAFKA \
  --role Writer

# App receives:
# KAFKA_BROKERS         — Comma-separated list of broker endpoints
# KAFKA_USER            — "token" (literal string — used as username)
# KAFKA_PASSWORD        — IAM API key (used as password in SASL/PLAIN)
# KAFKA_KAFKA_BROKERS_SASL — Same as KAFKA_BROKERS (redundant alias)
```

Event Streams uses SASL/PLAIN auth with `token` as the username and the API
key as the password. Verify the prefix doesn't clash with Kafka client env vars
your framework already expects (e.g., `KAFKA_BOOTSTRAP_SERVERS`).

### IBM Cloud Databases (PostgreSQL, MySQL, Redis, etc.)

```bash
ibmcloud ce application bind \
  --name my-app \
  --service-instance my-pg-instance \
  --prefix PG \
  --role Administrator

# ICD services inject a nested JSON structure:
# PG_CONNECTION — JSON with hosts, authentication, certificate info
```

ICD bindings use a nested `connection` JSON object rather than flat fields.
Your app needs to parse `PG_CONNECTION` as JSON to extract the host, port,
username, password, and TLS certificate. Example in Python:

```python
import os, json

conn = json.loads(os.environ["PG_CONNECTION"])
pg = conn["postgres"]
host = pg["hosts"][0]["hostname"]
port = pg["hosts"][0]["port"]
user = pg["authentication"]["username"]
password = pg["authentication"]["password"]
cert = pg["certificate"]["certificate_base64"]  # base64 PEM
```

---

## Removing a binding

```bash
ibmcloud ce application unbind \
  --name my-app \
  --binding <binding-name>
```

Get the binding name from `ibmcloud ce binding list`. Unbinding removes the
env var injection but does **not** delete the service credential from the
IBM Cloud service instance — clean that up separately if needed:

```bash
ibmcloud resource service-key-delete <credential-name>
```

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| `service instance not found` | Wrong name or wrong resource group targeted | `ibmcloud target -g <rg>` then retry; verify with `ibmcloud resource service-instances` |
| App receives no binding env vars | Binding created after app was started | Bindings inject on next app start/update — trigger a restart |
| `COS_ENDPOINTS` parsing fails | Endpoint JSON structure varies by COS plan | Log the raw value and confirm the JSON schema for your plan |
| ICD connection JSON missing cert | Certificate field name differs by DB type | Use `ibmcloud ce secret get` on the service-access secret to inspect the actual field names |
| Binding creation fails with IAM error | Account lacks permission to create service credentials | Requires `Administrator` or `Editor` on the target service instance |
