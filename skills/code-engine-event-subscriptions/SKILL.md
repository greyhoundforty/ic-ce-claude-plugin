---
name: code-engine-event-subscriptions
description: Use this skill when the user wants to trigger IBM Cloud Code Engine applications or jobs from events — scheduled cron timers, COS object storage events, or Kafka/Event Streams messages. Triggers on: 'event subscription', 'cron subscription', 'scheduled trigger', 'COS subscription', 'object storage event', 'Kafka subscription', 'Event Streams trigger', 'subscribe to events', 'CE eventing', 'CloudEvents', 'periodic timer', 'event-driven', 'trigger on file upload', 'trigger on schedule'.
---

# Code Engine Event Subscriptions

## Overview

CE has three built-in event subscription types that deliver events as HTTP POST
requests (to apps) or as `CE_*` environment variables (to jobs):

| Type | Triggers on | CLI resource |
|---|---|---|
| `cron` | A schedule (cron expression) | `ibmcloud ce subscription cron` |
| `cos` | COS object create or delete | `ibmcloud ce subscription cos` |
| `kafka` | Kafka/Event Streams message | `ibmcloud ce subscription kafka` |

All three use the [CloudEvents 1.0](https://cloudevents.io/) format for event
delivery. Apps receive CloudEvents as HTTP headers (`ce-*`) + POST body. Jobs
receive them as `CE_`-prefixed environment variables.

**Hard limit: 100 subscriptions of each type per CE project.**

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## Cron (periodic timer) subscriptions

### Creating a cron subscription

```bash
ibmcloud ce subscription cron create \
  --name hourly-report \
  --destination my-app \
  --schedule '0 * * * *' \
  --time-zone America/Chicago \
  --data '{"report_type":"summary"}' \
  --content-type application/json \
  --path /trigger
```

Key flags:

| Flag | Purpose | Default |
|---|---|---|
| `--destination` | Target app or job name | — |
| `--destination-type` | `app`, `job`, or `function` | `app` |
| `--schedule` | Cron expression (5-field) | every minute |
| `--time-zone` | IANA TZ name (`America/Chicago`) | UTC |
| `--data` | Custom body delivered to the app | — |
| `--content-type` | `Content-Type` header for `--data` | — |
| `--path` | URL subpath on the app | `/` |
| `--force` | Create even if destination doesn't exist yet | — |

### Cron expression format

Standard 5-field: `MIN HOUR DOM MON DOW`

```
'0 9 * * 1-5'    # 09:00 UTC Mon–Fri
'*/15 * * * *'   # every 15 minutes
'0 0 1 * *'      # midnight on the 1st of each month
```

**Always quote the expression** — unquoted `*` is expanded by the shell and
produces a broken command with no error message.

`--time-zone` must be an IANA database name (`America/New_York`, `Europe/Berlin`)
— not an abbreviation like `EST` or `CET`.

### Event payload delivered to apps (HTTP)

CloudEvents headers on the POST request:

| Header | Value |
|---|---|
| `ce-type` | `dev.knative.sources.ping` |
| `ce-source` | `/apis/v1/namespaces/<project>/pingsources/<subscription-name>` |
| `ce-id` | UUID (unique per firing) |
| `ce-time` | ISO 8601 timestamp |
| `ce-specversion` | `1.0` |
| `Content-Type` | whatever was passed to `--content-type` |

Body: the raw `--data` value (no envelope).

### Event payload delivered to jobs (env vars)

```
CE_TYPE=dev.knative.sources.ping
CE_SOURCE=/apis/v1/namespaces/<project>/pingsources/<subscription-name>
CE_ID=<uuid>
CE_TIME=<timestamp>
CE_SPECVERSION=1.0
CE_DATA=<raw --data value>
CONTENT_TYPE=<--content-type value>
```

### Managing cron subscriptions

```bash
ibmcloud ce subscription cron list
ibmcloud ce subscription cron get   --name hourly-report
ibmcloud ce subscription cron update --name hourly-report --schedule '0 */2 * * *'
ibmcloud ce subscription cron delete --name hourly-report
```

---

## COS (Object Storage) subscriptions

Fires whenever an object is written or deleted in a COS bucket.

### IAM prerequisite — must do this before anything else

CE needs **Notifications Manager** authorization on the COS instance. Without
it the subscription will be created without error but will never become ready.

In the IBM Cloud console:
**Manage → Access (IAM) → Authorizations → Create →**
- Source service: `Code Engine` → your specific project
- Target service: `Cloud Object Storage` → your specific instance
- Role: `Notifications Manager`

This authorization can only be set by an account administrator.

### Creating a COS subscription

```bash
ibmcloud ce subscription cos create \
  --name image-processor \
  --destination image-handler-app \
  --bucket my-uploads-bucket \
  --event-type write \
  --prefix uploads/raw/ \
  --suffix .jpg \
  --path /process
```

Key flags:

| Flag | Purpose | Notes |
|---|---|---|
| `--bucket` | COS bucket name | Must be regional, same region as CE project |
| `--event-type` | `write`, `delete`, or `all` | Default: `all` |
| `--prefix` | Plain-text prefix filter | No wildcards or regex |
| `--suffix` | Plain-text suffix filter | No wildcards or regex |
| `--path` | URL subpath on the app | Default: `/` |

**Bucket cannot be changed after creation.** To change the bucket, delete the
subscription and recreate it.

**Regional buckets only.** Cross-region and single-site (single-AZ) buckets
are not supported and will cause the subscription to silently fail.

### Event payload delivered to apps (HTTP)

| Header | Value |
|---|---|
| `ce-type` | `com.ibm.cloud.cos.document.write` or `...delete` |
| `ce-source` | `https://cloud.ibm.com/catalog/services/cloud-object-storage/<bucket>` |
| `ce-subject` | Object key (full path of the file) |
| `ce-id` | Per-event UUID |
| `ce-time` | RFC3339 timestamp |

Body:
```json
{
  "bucket": "my-uploads-bucket",
  "key": "uploads/raw/photo.jpg",
  "operation": "Object:Write",
  "notification": {
    "bucket_name": "my-uploads-bucket",
    "content_type": "image/jpeg",
    "event_type": "Object:Write",
    "object_etag": "d41d8cd98f00b204e9800998ecf8427e",
    "object_length": "204800",
    "object_name": "uploads/raw/photo.jpg",
    "request_id": "<uuid>",
    "request_time": "2025-05-03T12:00:00.000Z"
  }
}
```

For deletes: `operation` is `Object:Delete` and `object_etag`/`object_length`
are absent.

### Event payload delivered to jobs (env vars)

```
CE_TYPE=com.ibm.cloud.cos.document.write
CE_SUBJECT=uploads/raw/photo.jpg   # the object key
CE_DATA=<full JSON body above>
CE_ID=<uuid>
CE_TIME=<timestamp>
```

### Managing COS subscriptions

```bash
ibmcloud ce subscription cos list
ibmcloud ce subscription cos get    --name image-processor
ibmcloud ce subscription cos update --name image-processor --event-type write
ibmcloud ce subscription cos delete --name image-processor
```

---

## Kafka subscriptions

Consumes messages from an IBM Event Streams (Kafka) topic and delivers each
message as an event to a CE app or job.

### Step 1 — Create the credentials secret

Event Streams uses SASL/PLAIN authentication. The username is always the
literal string `token`; the password is the Event Streams API key:

```bash
ibmcloud ce secret create \
  --name kafka-creds \
  --format generic \
  --from-literal username=token \
  --from-literal password=<EVENT_STREAMS_APIKEY>
```

Get the API key from the Event Streams service credentials JSON (`apikey` field).

### Step 2 — Get the broker hostnames

Event Streams broker pattern:
```
broker-<N>-<instance-id>.kafka.svc07.<region>.eventstreams.cloud.ibm.com:9093
```

Retrieve from the Event Streams console or from the service credentials JSON
under `kafka_brokers_sasl`. Always use port **9093** (TLS) — plain 9092 is not
available on Event Streams.

### Step 3 — Create the subscription

Specify all brokers for fault tolerance:

```bash
ibmcloud ce subscription kafka create \
  --name order-events \
  --destination order-processor-app \
  --secret kafka-creds \
  --topic orders \
  --broker broker-0-abc123.kafka.svc07.us-south.eventstreams.cloud.ibm.com:9093 \
  --broker broker-1-abc123.kafka.svc07.us-south.eventstreams.cloud.ibm.com:9093 \
  --broker broker-2-abc123.kafka.svc07.us-south.eventstreams.cloud.ibm.com:9093 \
  --consumer-group my-ce-consumer-group
```

Key flags:

| Flag | Purpose | Notes |
|---|---|---|
| `--secret` | CE secret with `username` + `password` keys | Required |
| `--topic` | Kafka topic name | Required |
| `--broker` | Broker `host:port` — repeat for each broker | Required |
| `--consumer-group` | Custom consumer group ID | Auto-generated if omitted |

### Consumer group behaviour

- If `--consumer-group` is omitted CE auto-generates `knative-kafka-source-<UUID>`
- Consumer group **cannot be changed via `update`** — delete and recreate
- New subscriptions start consuming from the **latest offset** — historical
  messages already on the topic are not replayed
- If you specify a `--consumer-group` that already has committed offsets, the
  subscription resumes from those offsets (useful for continuity after a
  subscription delete/recreate)

### Event payload delivered to apps (HTTP)

| Header | Value |
|---|---|
| `ce-type` | `dev.knative.kafka.event` |
| `ce-id` | `<partition>:<offset>` e.g. `0:167` |
| `ce-subject` | `partition:<N>#<offset>` |
| `ce-source` | `/apis/v1/namespaces/<project>/kafkasources/<name>#<topic>` |
| `Content-Type` | Passed through from the Kafka message (if set by producer) |

Body: raw Kafka message value bytes.

### Event payload delivered to jobs (env vars)

Each Kafka message triggers a **separate job run**:

```
CE_DATA=<raw message payload>
CE_TYPE=dev.knative.kafka.event
CE_ID=0:167
CE_SUBJECT=partition:0#167
```

### Managing Kafka subscriptions

```bash
ibmcloud ce subscription kafka list
ibmcloud ce subscription kafka get    --name order-events
ibmcloud ce subscription kafka delete --name order-events
```

**Delete the subscription before deleting the secret.** CE uses the stored
credentials to remove the consumer group from Event Streams during deletion.
Deleting the secret first causes `subscription kafka delete` to fail.

---

## Common failure patterns

### Orphaned subscriptions
Deleting the destination app or job does **not** delete the subscription. It
enters `ready: false` silently, consumes quota, and will resume firing if the
destination is recreated with the same name. Always delete subscriptions
explicitly before deleting their destination.

### Triggered job run log retention
Job runs triggered by event subscriptions are auto-deleted after **10 minutes**.
Logs are kept for **1 hour only**. If you need durable job run history, forward
logs to IBM Log Analysis before the run is garbage-collected.

### Subscription limit
100 subscriptions per type per CE project (100 cron + 100 COS + 100 Kafka).
Plan for multi-bucket or multi-topic patterns accordingly.

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Create / update / delete subscriptions | Code Engine Developer |
| View subscription status | Code Engine Reader |
| Set Notifications Manager auth on COS | Account Administrator |
| Create Event Streams service credentials | `Editor` on Event Streams instance |
