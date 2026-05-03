---
name: code-engine-networking
description: Use this skill when the user wants to configure custom domains, control app visibility, set up VPC connectivity, manage project egress, or handle service-to-service networking in IBM Cloud Code Engine. Triggers on: 'custom domain', 'domain mapping', 'TLS certificate', 'private endpoint', 'public visibility', 'project visibility', 'VPC egress', 'CE networking', 'service to service', 'internal DNS', 'project egress IP', 'allowlist', 'CE ingress'.
---

# Code Engine Networking

## Networking model overview

Every CE project has three visibility layers:

| Visibility | Reachable from | DNS suffix |
|---|---|---|
| `public` | Anyone on the internet | `<app>.us-south.codeengine.appdomain.cloud` |
| `private` | IBM Cloud private network (VPC, Direct Link, Satellite) | `<app>.private.us-south.codeengine.appdomain.cloud` |
| `project` | Other apps/jobs within the same CE project | `<app>.project.us-south.codeengine.appdomain.cloud` |

An app can expose multiple endpoints simultaneously — for example, a public
endpoint for external clients and a project-internal endpoint for sidecar
services.

---

## Prerequisites for every session

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r us-south
ibmcloud ce project select --name <project-name>
```

---

## App visibility

Set at create time or change with update:

```bash
# Public (default)
ibmcloud ce application create --name my-app --image ... --visibility public

# Private network only
ibmcloud ce application create --name my-app --image ... --visibility private

# Project-internal only
ibmcloud ce application create --name my-app --image ... --visibility project

# Change visibility on an existing app
ibmcloud ce application update --name my-app --visibility private
```

`visibility` controls which endpoint(s) CE creates. Setting `private` does not
remove the public endpoint — you must explicitly set it and there is no "both"
flag; if you need both, use a custom domain mapping on the public side.

---

## Custom domain mappings

Custom domains let you serve a CE app from your own domain
(e.g., `api.example.com`) instead of the default `*.codeengine.appdomain.cloud`
hostname.

### Prerequisites

1. A TLS certificate for the domain (cert + key). Self-signed certs work for
   testing; use Let's Encrypt or IBM Certificate Manager for production.
2. The cert stored as a CE TLS secret.
3. DNS control to add a CNAME record.

### Step 1 — Create the TLS secret

```bash
ibmcloud ce secret create \
  --name api-example-com-tls \
  --format tls \
  --cert /path/to/fullchain.pem \
  --key /path/to/privkey.pem
```

The cert file must include the full chain (leaf + intermediates). Bare leaf
certs cause TLS handshake failures on mobile clients.

### Step 2 — Create the domain mapping

```bash
ibmcloud ce domainmapping create \
  --domain api.example.com \
  --target my-app \
  --tls-secret api-example-com-tls
```

### Step 3 — Configure DNS

After creating the mapping, get the CNAME target CE generated:

```bash
ibmcloud ce domainmapping get --domain api.example.com
# Look for the "CNAME target" field in the output
```

Add a CNAME record in your DNS provider:
```
api.example.com  CNAME  <cname-target>.us-south.codeengine.appdomain.cloud
```

DNS propagation can take up to 48 hours but is typically under 5 minutes for
major providers.

### Wildcard domains

```bash
ibmcloud ce domainmapping create \
  --domain "*.example.com" \
  --target my-app \
  --tls-secret wildcard-example-com-tls
```

Wildcard TLS certs must be issued for `*.example.com` — not bare `example.com`.

### Managing domain mappings

```bash
ibmcloud ce domainmapping list
ibmcloud ce domainmapping get --domain api.example.com
ibmcloud ce domainmapping delete --domain api.example.com
```

---

## Service-to-service networking (project-internal)

Apps within the same CE project can call each other using the project-internal
DNS name without leaving the project's network — no authentication header or
public endpoint needed.

### Internal DNS pattern

```
http://<app-name>.<project-name>.<region>.svc.cluster.local
```

CE also provides a shorter alias:

```
http://<app-name>
```

The short name works when both caller and target are in the same CE project.
Verify it resolves from within the project by checking the app's
`PROJECT_DNS_ZONE` env var (CE injects this automatically).

### Example: frontend calling a backend API

```python
import os
import requests

# CE injects the project DNS zone; build the internal URL
backend_url = f"http://backend-api"
response = requests.get(f"{backend_url}/health")
```

For project-visibility apps, set `--visibility project` on the target to
prevent it from being accidentally exposed publicly:

```bash
ibmcloud ce application update --name backend-api --visibility project
```

---

## Project egress IPs

By default, outbound traffic from CE apps and jobs uses a shared IBM-managed
egress IP pool. The IPs are not guaranteed stable and can change.

### Getting the current egress IPs

```bash
ibmcloud ce project get --name my-project
# Look for the "Egress IPs" section
```

### VPC-connected projects and egress

When a CE project is VPC-connected (configured at project creation — see the
projects skill), outbound traffic flows through the VPC. The egress IP is the
private IP of the CE network interface in the VPC subnet.

To control which IP external services see (e.g., for IP allowlisting), attach
a Floating IP to the VPC subnet or use a VPC Public Gateway with a reserved IP:

```bash
# Attach a Public Gateway with a Floating IP to the VPC subnet used by CE
ibmcloud is public-gateway-create ce-pgw <vpc-id> us-south-1
ibmcloud is subnet-update <subnet-id> --public-gateway-id <pgw-id>
```

Once attached, all CE egress from that subnet uses the Public Gateway's
Floating IP — this is the IP to give to external services for allowlisting.

---

## Ingress allowlisting (restricting inbound traffic)

CE does not have a native IP allowlist feature for app ingress. Options:

1. **Application-level** — Inspect `X-Forwarded-For` in the app and reject
   requests from disallowed IPs. Note: this header can be spoofed; use only
   as a defence-in-depth measure.

2. **Private visibility** — Set `--visibility private` to restrict access to
   the IBM Cloud private network. Combine with VPC ACLs or Security Groups
   to control which VPC resources can reach the private endpoint.

3. **IBM Cloud Internet Services (CIS)** — Put CIS in front of the public CE
   endpoint and use CIS firewall rules for IP allowlisting. CIS connects to CE
   via the public endpoint; set the CE app to trust only CIS origin IPs.

---

## IAM requirements

| Operation | Minimum IAM role |
|---|---|
| Create / update / delete domain mappings | Code Engine Developer |
| Change app visibility | Code Engine Developer |
| Create TLS secrets for domain mappings | Code Engine Developer |
| Create VPC-connected project (network wiring at create time) | Code Engine Manager |

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| Custom domain returns 404 | CNAME not yet propagated | Wait and re-check; use `dig api.example.com CNAME` to verify |
| TLS handshake error on custom domain | Incomplete cert chain | Rebuild the TLS secret with the full chain PEM |
| App not reachable from another app | Target app is `visibility public`, caller uses internal name | Use the full public URL or set target to `visibility project` |
| Egress IP keeps changing | Default shared egress pool | Attach a VPC Public Gateway with Floating IP (VPC-connected project required) |
| `domainmapping create` fails | TLS secret format wrong or cert/key mismatch | Re-create the TLS secret; verify with `openssl x509 -noout -text -in cert.pem` |
