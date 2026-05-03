---
name: code-engine-projects
description: Use this skill when the user wants to create, select, manage, or delete IBM Cloud Code Engine projects, or when setting up IAM access, resource groups, or VPC connectivity for Code Engine. Triggers on: 'create CE project', 'select project', 'project lifecycle', 'Code Engine IAM', 'VPC connected project', 'project region', 'resource group', 'project current', 'Manager role', 'Developer role'.
---

# Code Engine Projects

## What a project is

A project is the top-level isolation boundary in Code Engine. All apps, jobs,
builds, secrets, configmaps, and service bindings live inside a project. Projects
are scoped to a single **region** and a single **resource group** — you cannot
move resources between projects after creation.

One project per region per resource group is the practical limit for most
accounts (IBM may allow more by quota request).

---

## Prerequisites

```bash
ibmcloud login --apikey $IBMCLOUD_API_KEY -r <region>
ibmcloud target -g <resource-group>
```

Always target the correct resource group before creating or listing projects —
the CLI only shows projects in the currently targeted resource group.

---

## Creating a project

```bash
ibmcloud ce project create --name my-project --region us-south
```

Creating a project takes 1–3 minutes. Add `--no-wait` to return immediately and
poll separately:

```bash
ibmcloud ce project create --name my-project --no-wait
ibmcloud ce project get --name my-project   # poll until status = active
```

**IAM requirement:** `Code Engine Manager` platform role (or higher) on the
Code Engine service in the target resource group. The Developer role is not
sufficient for project create/delete.

Supported regions (as of 2025):

| Region ID | Location |
|---|---|
| `us-south` | Dallas |
| `us-east` | Washington DC |
| `eu-de` | Frankfurt |
| `eu-gb` | London |
| `jp-tok` | Tokyo |
| `au-syd` | Sydney |
| `br-sao` | São Paulo |
| `ca-tor` | Toronto |

---

## Selecting a project (required before every CE session)

Project selection is **not sticky across logins**. This is the most common source
of "command ran against the wrong project" incidents:

```bash
ibmcloud ce project select --name my-project
```

After selecting, verify:

```bash
ibmcloud ce project current
# Output: Getting the current project...
# Name:       my-project
# ID:         <uuid>
# ...
```

Automate the select step in scripts so it is never accidentally skipped:

```bash
#!/usr/bin/env bash
set -euo pipefail

ibmcloud login --apikey "$IBMCLOUD_API_KEY" -r us-south --quiet
ibmcloud target -g my-resource-group
ibmcloud ce project select --name my-project
```

---

## Listing and inspecting projects

```bash
# List all projects in the currently targeted resource group
ibmcloud ce project list

# Get details for a specific project (status, region, resource group, ID)
ibmcloud ce project get --name my-project
```

The project ID (UUID) is needed when using the CE REST API directly or when
configuring Terraform.

---

## Deleting a project

```bash
ibmcloud ce project delete --name my-project
```

**Deletion is permanent and cascading** — all apps, jobs, builds, secrets, and
configmaps inside the project are deleted. There is no soft-delete or recovery.

Add `--force` to skip the confirmation prompt (required in non-interactive
scripts):

```bash
ibmcloud ce project delete --name my-project --force
```

**IAM requirement:** `Code Engine Manager` role.

---

## IAM roles for Code Engine

Code Engine uses platform IAM roles. Assign them at the **service** level
(Code Engine) scoped to the target resource group.

| Role | What it allows |
|---|---|
| Reader | View apps, jobs, projects; read logs |
| Writer | Same as Reader + create/update/delete apps, jobs, builds, secrets, configmaps |
| Developer (custom) | Alias for Writer in most CE docs — create/update/delete resources within a project |
| Manager | Everything + create/delete projects, manage project-level settings |

Assign via the IBM Cloud console (IAM → Manage → Access → Users → Access
policies) or via CLI:

```bash
ibmcloud iam user-policy-create <user-email> \
  --roles Developer \
  --service-name codeengine \
  --resource-group-name my-resource-group
```

For service IDs (used by CI/CD pipelines):

```bash
ibmcloud iam service-policy-create <service-id-name> \
  --roles Developer \
  --service-name codeengine \
  --resource-group-name my-resource-group
```

---

## VPC-connected projects

By default, CE projects run on IBM-managed network infrastructure with outbound
internet access. To connect a CE project to your own VPC (for access to
VPC-hosted databases, private endpoints, or other VPC resources), you must
configure VPC connectivity at project creation time — **it cannot be added to an
existing project**.

### Pre-requisites

1. A VPC with at least one subnet in the same region as the CE project
2. A security group that allows outbound traffic from CE (and inbound if CE apps
   need to receive traffic from VPC resources)
3. The subnet and security group IDs

### Creating a VPC-connected project

```bash
ibmcloud ce project create \
  --name my-vpc-project \
  --region us-south \
  --subnet-id <subnet-id> \
  --security-group-id <sg-id>
```

You can attach multiple subnets (for multi-zone redundancy):

```bash
ibmcloud ce project create \
  --name my-vpc-project \
  --region us-south \
  --subnet-id <subnet-id-zone-1> \
  --subnet-id <subnet-id-zone-2> \
  --security-group-id <sg-id>
```

### What VPC connectivity enables

- Apps and jobs can reach private VPC endpoints (databases, VMs, load balancers)
- Outbound traffic from CE flows through the VPC (can use VPC flow logs for
  auditing)
- Required for accessing IBM Cloud services configured with private-only
  endpoints (e.g., COS with a private service endpoint, private PostgreSQL)

### What VPC connectivity does NOT do

- Does not make CE apps reachable *from* the VPC by default — that requires
  setting app visibility to `private` and configuring VPC routing
- Does not restrict inbound public traffic to apps — use `--visibility private`
  for that

---

## Multi-project patterns

### Dev / staging / prod isolation

The recommended pattern is one project per environment in the same resource group:

```
resource group: my-app-rg
  ├── project: my-app-dev    (us-south)
  ├── project: my-app-staging (us-south)
  └── project: my-app-prod   (us-south)
```

IAM policies can be scoped per project by using the project's resource ID as a
condition, giving dev teams write access to dev/staging but read-only to prod.

### Cross-region disaster recovery

CE does not replicate across regions automatically. For multi-region setups,
create a project in each region and use IBM Cloud Internet Services (CIS) or
a global load balancer to route traffic:

```
project: my-app-us-south  (primary)
project: my-app-eu-de     (DR)
```

---

## Common failure patterns

| Symptom | Likely cause | Fix |
|---|---|---|
| `Project not found` | Wrong resource group targeted | `ibmcloud target -g <correct-rg>` then retry |
| CE commands affect wrong project | Project select skipped after login | Always run `ibmcloud ce project select` after login |
| `You are not authorized` on project create | Missing Manager role | Assign `Code Engine Manager` IAM role |
| VPC-connected project can't reach VPC resources | Security group too restrictive | Add outbound rules to the SG for the target VPC CIDR |
| Can't add VPC connectivity to existing project | VPC is set at create time only | Create a new project with VPC config; migrate resources |
