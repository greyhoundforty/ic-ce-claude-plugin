# IBM Cloud Code Engine — Claude Code Plugin

## Project overview

Building a Claude Code plugin for IBM Cloud Code Engine — equivalent in scope to
the AWS Serverless plugin on the Claude plugin marketplace. The goal is to bundle
deep Code Engine domain knowledge (skills) + live API access (MCP server) into a
single installable unit that can eventually be submitted to the Anthropic plugin
directory.

The author is an IBM Partner Technical Specialist with deep expertise in IBM Cloud
VPC, Code Engine, PowerVS, Transit Gateway, IKS/ROKS, and Object Storage. Treat
responses accordingly — no need to explain IBM Cloud basics.

---

## What a Claude Code plugin is

A plugin is a directory with this structure:

```
plugin-root/
├── .claude-plugin/
│   └── plugin.json     # manifest (name, version, description)
├── skills/
│   └── <skill-name>/
│       └── SKILL.md    # YAML frontmatter + instruction body
├── agents/             # optional custom agents
├── hooks/
│   └── hooks.json      # optional event hooks
└── .mcp.json           # optional MCP server wiring
```

Key rules:
- Skills live at `skills/<name>/SKILL.md`, NOT inside `.claude-plugin/`
- Skill names are namespaced: a skill called `apps` in plugin `ibmcloud-code-engine`
  becomes `/ibmcloud-code-engine:apps`
- Skills activate automatically based on context (model-invoked via `description`)
- Test locally with `claude --plugin-dir ./ibmcloud-code-engine`
- Reload without restarting with `/reload-plugins`

---

## Current project state

All phases complete as of 2026-05-03:

- [x] `.claude-plugin/plugin.json` — manifest (name: ibmcloud-code-engine, v0.1.0)
- [x] `skills/` — 8 skills covering all planned areas (see table below)
- [x] `.mcp.json` — wired to `ibmcloud --mcp-transport stdio` with unified CE tool list
- [x] `README.md` — install, usage, dev workflow, project structure
- [x] `tests/` — pytest suite: 144 tests across manifest, MCP config, and all 8 skills
- [x] `mise.toml` — `test`, `validate`, `reload`, `check` tasks

MCP server uses the official IBM Cloud CLI built-in MCP transport (`ibmcloud --mcp-transport stdio`),
not a separate server process. No `ibmcloud-vpc-mcp` dependency.

---

## Planned skills

These are the skill areas to cover, modeled on what makes the AWS Serverless plugin
useful — opinionated, IBM-specific guidance Claude wouldn't have from training data:

| Skill name | Covers |
|---|---|
| `code-engine-apps` | Creating/updating/scaling CE applications, image-based deploys |
| `code-engine-jobs` | Batch job definitions, job runs, array jobs |
| `code-engine-builds` | Source-to-image builds, Dockerfile builds, build strategies |
| `code-engine-projects` | Project lifecycle, IAM access, resource groups |
| `code-engine-secrets-configmaps` | Secret/configmap creation, binding to apps/jobs |
| `code-engine-networking` | VPC connectivity, custom domains, project egress |
| `code-engine-observability` | Platform logs, LogDNA, `ibmcloud ce` log commands |
| `code-engine-service-bindings` | Binding IBM Cloud services (COS, Cloudant, etc.) |

---

## IBM Cloud context

### Auth / CLI conventions
- API key auth via `ibmcloud login --apikey $IBMCLOUD_API_KEY -r <region>`
- Secrets managed with `fnox` — never hardcode keys
- Region targeting: `ibmcloud target -r us-south`
- CE project select required before any CE commands: `ibmcloud ce project select -n <name>`

### Code Engine fundamentals
- **Apps** — long-running HTTP workloads, scale-to-zero, Knative under the hood
- **Jobs** — batch/run-to-completion, support array indices via `JOB_INDEX`
- **Builds** — source-to-image via Buildpacks or Dockerfile; output pushed to ICR or external registry
- **Projects** — isolation boundary; one project per region per resource group
- **Bindings** — first-class IBM Cloud service integration via service credentials

### Common gotchas to capture in skills
- Project must be selected before every CE CLI session (not sticky across logins)
- `--wait` flag behavior differs between `application create` and `application update`
- Registry access secrets must be created before referencing private images
- VPC-connected CE projects require a Subnet + Security Group; not default behavior
- IAM: `Code Engine Developer` role needed for most operations; `Manager` for project create/delete
- Scale-to-zero cold start can be misleading in health checks — document min-instances pattern

---

## Toolchain

- **Task runner**: `mise` — tasks defined in `mise.toml`
- **Secrets**: `fnox` — e.g., `fnox run -- ibmcloud login --apikey $IBMCLOUD_API_KEY`
- **Language**: Python (junior-to-intermediate level; prefer well-commented, educational code)
- **IBM Cloud CLI plugins required**: `code-engine`, `container-registry`

---

## Development workflow

```bash
# load plugin locally for testing (no install needed)
claude --plugin-dir ./ibmcloud-code-engine

# inside the session, reload after edits
/reload-plugins

# test a skill
/ibmcloud-code-engine:code-engine-apps

# when ready to submit
# → claude.ai/settings/plugins/submit
```

---

## Do / don't

**Do:**
- Explain the *why* behind implementation choices (educational comments)
- Follow IBM Cloud CLI flag conventions exactly (`--name`, `--image`, `--registry-secret`, etc.)
- Include real `ibmcloud ce` command examples in skills
- Keep skill `description` frontmatter tightly scoped — it controls when Claude activates the skill

**Don't:**
- Put anything other than `plugin.json` inside `.claude-plugin/`
- Use placeholder API keys or fake credentials anywhere
- Add skills for things already well-covered by Claude's training (generic Dockerfile
  syntax, generic HTTP concepts) — focus on IBM-specific patterns and gotchas
